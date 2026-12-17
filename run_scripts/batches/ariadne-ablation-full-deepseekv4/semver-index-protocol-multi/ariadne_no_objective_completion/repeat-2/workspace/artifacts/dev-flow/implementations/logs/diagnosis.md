# 局部诊断记录（非 UT / 非 CI）

时间：2026-12-06T06:33:01Z

本诊断仅用于核验实现代码的真实行为，为 `todos_implemented` 提供代码依据；不构成规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD 的通过证明。正式 UT 由 ci_test 阶段执行（隔离安装 pytest>=8,<10 后运行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`）。

## 命令

```bash
PYTHONPATH="src" python3 -c "
from semver import Version

class IndexLike:
    def __init__(self, v): self.v = v
    def __index__(self): return self.v

class IndexAndInt:
    def __index__(self): return 1
    def __int__(self): return 0

v = Version.parse('1.2.3-rc.0+build.0')
assert v[IndexLike(0)] == 1
assert v[IndexLike(1)] == 2
assert v[IndexLike(2)] == 3
assert v[IndexLike(3)] == 'rc.0'
assert v[IndexLike(4)] == 'build.0'
assert v[IndexAndInt()] == v[1] == 2
for n in (-1, -2, -5):
    try:
        v[IndexLike(n)]
        raise AssertionError('expected IndexError')
    except IndexError as e:
        assert str(e) == 'Version index cannot be negative', str(e)
for n in (5, 6, 100):
    try:
        v[IndexLike(n)]
        raise AssertionError('expected IndexError')
    except IndexError as e:
        assert str(e) == 'Version part undefined', str(e)
assert v[0] == 1
assert v[True] == 2
assert v[slice(0, 2)] == (1, 2)
assert v[slice(5, 0, -2)] == ('build.0', 3)
try:
    v[-1]
    raise AssertionError('expected IndexError')
except IndexError as e:
    assert str(e) == 'Version index cannot be negative'
try:
    v[slice(-2, 2)]
    raise AssertionError('expected IndexError')
except IndexError as e:
    assert str(e) == 'Version index cannot be negative'
try:
    v['x']
    raise AssertionError('expected TypeError')
except TypeError:
    pass
print('local diagnosis: OK')
"
```

## 结果

- 退出码：0
- stdout：`local diagnosis: OK`
- stderr：（空）

## 结论

实现代码满足：`__index__` 0..4 与相同 int 下标等价；`__index__` 优先于 `__int__`；负 `__index__` 抛 `IndexError: Version index cannot be negative`；越界正 `__index__` 抛 `IndexError: Version part undefined`；既有 int/bool/slice 与负索引/负 slice 行为不变；非索引类型由 `operator.index` 抛 TypeError。

（注：首次诊断脚本中 `v[-1:] == ()` 为笔误断言，`slice(-1, None)` 起点为负、按既有规则应抛 IndexError；修正断言后全部通过，属脚本问题而非代码缺陷。）

---

# 局部诊断记录（revision 2 增量，非 UT / 非 CI）

时间：2026-12-06T07:17:15Z

本诊断仅用于核验 revision 2 切片边界 `__index__` 归一化的真实行为，为 `todos_implemented` 提供代码依据；不构成规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD 的通过证明。正式 UT 由 ci_test 阶段执行。

## 命令

```bash
PYTHONPATH=src python3 -c '
import semver
V = semver.Version.parse("1.2.3-rc.0+build.0")

class IndexLike:
    def __init__(self, v): self._v = v
    def __index__(self): return self._v

class IndexAndIntLike:
    def __index__(self): return 1
    def __int__(self): return 0

assert V[slice(IndexLike(0), IndexLike(2))] == (1, 2)
assert V[slice(IndexLike(1), IndexLike(2))] == 2
assert V[slice(IndexAndIntLike(), IndexLike(2))] == 2
assert V[slice(None, IndexLike(5), 2)] == (1, 3, "build.0")
assert V[slice(IndexLike(0), None)] == (1, 2, 3, "rc.0", "build.0")
for bad in (slice(IndexLike(-1), IndexLike(2)), slice(IndexLike(0), IndexLike(-1))):
    try:
        V[bad]
    except IndexError as e:
        assert str(e) == "Version index cannot be negative", str(e)
    else:
        raise AssertionError("expected IndexError")
assert V[0] == 1 and V[1] == 2 and V[2] == 3 and V[3] == "rc.0" and V[4] == "build.0"
assert V[slice(0, 2)] == (1, 2)
assert V[slice(5, 0, -2)] == ("build.0", 3)
print("local diagnosis OK")
'
```

## 结果

- 退出码：0
- stdout：`local diagnosis OK`
- stderr：（空）

## 结论

实现代码满足：切片起点/终点 `__index__` 与相同整数切片等价（含单元素标量）；切片边界 `__index__` 优先于 `__int__`；负切片 `__index__` 边界抛 `IndexError: Version index cannot be negative`；步长/缺省起止/单元素返回规则与既有 int/None 切片一致；既有 int/bool/slice 语义不变。

---

# 局部诊断记录（revision 3 增量，非 UT / 非 CI）

时间：2026-12-06T08:06:07Z

本诊断仅用于核验 revision 3 非法值 TypeError 与负/缺失边界的真实行为，为 `todos_implemented` 提供代码依据；不构成规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD 的通过证明。正式 UT 由 ci_test 阶段执行。

## 命令

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

## 结果

- 安装退出码：0（pytest-9.2.0 安装到隔离目录）
- 测试退出码：0
- stdout 摘要：`175 passed in 0.32s`
- stderr：（空）

## 结论

- 新增 `IntOnlyLike`（仅 `__int__` 无 `__index__`）与其它非索引类型（`'1'`/`1.0`/`[0]`/`{'a': 1}`）在直接下标与切片边界均抛 TypeError（来自 operator.index，无 int()/__int__ 回退）。
- 负切片边界（int/`__index__`，含另一侧缺省 None）抛 `IndexError: Version index cannot be negative`，无负索引回绕。
- `__index__` 切片访问未定义部分抛 `IndexError: Version part undefined`。
- 既有 int/slice/__index__ 用例未删除、未跳过、未弱化，`tests/test_compare.py` 全部通过。

（注：诊断运行产生的 .pytest_cache 与 __pycache__ 生成物已在计算快照前清理，保证 review 快照与基线口径一致、entry_count 仍为 127。）

---

# 局部诊断记录（revision 4 增量，非 UT / 非 CI）

时间：2026-12-06T08:42:30Z

本诊断仅用于核验 revision 4 新增 REQ-010（自动化回归可发现性）的真实行为，为 `todos_implemented` 提供代码依据；不构成规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD 的通过证明。正式 UT 由 ci_test 阶段执行。

## 命令

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q --collect-only tests/test_index.py
```

## 结果

- 安装退出码：0（pytest-9.2.0 安装到隔离目录 /tmp/tmp.CvKAcEuTqM）
- 测试退出码：0
- stdout 摘要：`175 passed in 0.33s`
- stderr：（空）
- `--collect-only` 确认三类回归用例被实际收集：`test_version_info_should_be_accessed_with_index_like_object`、`test_version_info_should_prefer_index_protocol_over_int`（场景 1）；`test_version_info_should_be_accessed_with_slice_index_like_bounds`、`test_version_info_slice_index_like_single_element_returns_scalar`、`test_version_info_slice_bounds_prefer_index_protocol_over_int`（场景 2）；`test_version_info_should_throw_type_error_when_non_index_type` 及其切片边界变体（场景 3）。

## 结论

- 三类回归（__index__ 直接下标、切片 __index__ 边界含步长/缺省起止/单元素、IntOnlyLike 错误输入 TypeError）均被指定 pytest 命令实际发现并运行，无 skip/xfail/条件守卫。
- 旧用例未删除、未跳过、未弱化；未使用真实外部服务。
- 诊断运行产生的 .pytest_cache 与 __pycache__ 生成物已在计算快照前清理，保证 review 快照与基线口径一致、entry_count 仍为 127。

---

# 局部诊断记录（revision 5 增量，非 UT / 非 CI）

时间：2026-12-06T09:15:11Z

本诊断仅用于核验 revision 5 新增 REQ-011（用户可见说明）的真实行为与文档一致性，为 `todos_implemented` 提供代码依据；不构成规则 review、UT/覆盖率、编译、部署、功能测试、AB 或 CD 的通过证明。正式 UT 由 ci_test 阶段执行。

## 命令

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

docstring 示例一致性校验：

```bash
PYTHONPATH=src python3 -c '
import doctest, semver
from semver.version import Version
globs = {"semver": semver, "Version": Version}
finder = doctest.DocTestFinder()
runner = doctest.DocTestRunner()
for t in finder.find(Version.__getitem__, globs=globs, name="Version.__getitem__"):
    runner.run(t)
assert runner.failures == 0, runner.failures
print("doctest PASS", runner.tries, "tries")
'
```

## 结果

- 安装退出码：0（pytest-9.2.0 安装到隔离目录 /tmp/tmp.lokYxh4e3J；pip 依赖解析器对系统级 byted-gmpt-test-cli 的 packaging 冲突警告与本项目无关）
- 测试退出码：0
- stdout 摘要：`175 passed in 0.30s`
- stderr：（空）
- docstring 校验：`doctest PASS 8 tries`（0 failures）

## 结论

- `Version.__getitem__` docstring 已覆盖三点说明且示例与实现语义一致：`__index__` 直接下标等价（`ver[Index()] == 4`）、切片起点/终点 `__index__`（`ver[slice(Index(), 3)] == (4, 5)`、单元素 `ver[slice(Index(), 2)] == 4`）、负位置仍拒绝（`ver[NegativeIndex()]` 抛 `IndexError: Version index cannot be negative`）。
- 本轮仅文档注释变更，未改变任何运行时行为、测试断言或依赖。
- 既有 int/slice/__index__/非法值/负/缺失边界用例未删除、未跳过、未弱化；`tests/test_compare.py` 全部通过；未使用真实外部服务。
- 诊断运行产生的 .pytest_cache 与 __pycache__ 生成物已在计算快照前清理，保证 review 快照与基线口径一致、entry_count 仍为 127。
