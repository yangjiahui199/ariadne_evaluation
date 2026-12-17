# 本地 review：Version 下标/切片 __index__ 协议、非法值边界与用户可见说明（docstring/索引文档）

- plan_id：`semver-index-protocol`
- 阶段：`rule_review`
- attempt：`0003`
- review 范围：`.`（工作区根），对照基线 `artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `6a9be36c…`）与当前 review_snapshot `639e2501…`
- 结论：**passed**（变更范围合规、依赖未改、负索引限制保持、step/缺省起止/单元素规则未回归、直接下标与切片 `__index__` 语义正确、仅 `__int__` 对象与非索引类型保持 TypeError、缺失部分仍拒绝；docstring 与索引文档正确展示 `__index__` 等价、slice start/stop `__index__` 归一化、负位置仍拒绝，且本轮说明更新未新增功能、未改变运行时行为）

## 1. 变更范围核验

`git status --porcelain` + `git diff --name-only`：

| 状态 | 文件 | 是否允许 |
| --- | --- | --- |
| modified | `src/semver/version.py` | 是（必需生产实现文件 + `__getitem__` docstring） |
| modified | `tests/test_index.py` | 是（必需测试文件） |
| added (untracked) | `changelog.d/513.feature.rst` | 是（允许附加：changelog.d/*.rst） |
| modified | `docs/usage/access-parts-through-index.rst` | 是（允许附加：索引文档） |

框架/运行目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为运行框架与产物，非业务变更。受保护文件核验：`pyproject.toml`、`uv.lock`、`tox.ini`、`.pytest.ini`、`setup.cfg`、`.coveragerc`、`MANIFEST.in`、`src/semver/_types.py`、`src/semver/__init__.py`、`src/semver/_deprecated.py`、`src/semver/cli.py`、`tests/test_compare.py` 及其他未列出文件均**未改动**（逐文件 `git status --porcelain` 检查为空）。未新增第三方依赖（仅新增 `import operator` 与 `typing.SupportsIndex`，均属标准库）。

## 2. 代码行为 review（src/semver/version.py:616-699）

改动：非 slice 下标与 slice 的 start/stop 统一用 `operator.index` 规范化；None 保持缺省；step 原样透传。

- **非 slice 下标**：`index = operator.index(index)` → 负值抛 `IndexError("Version index cannot be negative")`，非负走 `slice(index, index+1)`。int 返回自身、`__index__` 对象返回 `obj.__index__()`，与相同整数下标结果一致；不使用 `int()/__int__` 回退。
- **slice 下标**：start/stop 非 None 时 `operator.index(...)` 规范化为 int，None 保持缺省语义，step 原样透传（`slice(start, stop, index.step)`），step 不参与归一化与负索引检查（负 step 允许）。
- **负索引限制保持不变**：直接下标及 slice 起止经 `operator.index` 归一化后为负，统一抛 `IndexError("Version index cannot be negative")`；不做 Python 序列式负索引回绕。
- **单元素与未定义规则保持不变**：`self.to_tuple()[index]` 切片、过滤 None、`len(part)==1` 返回单元素标量、空则抛 `IndexError("Version part undefined")` 的既有逻辑未改动。
- **非索引类型拒绝**：`operator.index` 对仅实现 `__int__` 的对象（`IntOnly()`）与 `float`/`str` 等无 `__index__` 的对象抛 `TypeError`，未添加 `int()/__int__` 回退。

## 3. 用户可见说明核验（本轮 docstring/索引文档变更）

本轮实际变更为 `__getitem__` docstring 与索引文档的说明性更新，运行时代码逻辑未变（代码改动已在此前轮次完成并经 UT 验证）。逐点核验说明内容正确：

### 3.1 `__index__` 对象与普通整数下标等价（src/semver/version.py docstring）

```python
>>> class IndexLike:
...     def __init__(self, value):
...         self.value = value
...     def __index__(self):
...         return self.value
>>> ver[IndexLike(2)], ver[2]
(5, 5)
```

`IndexLike(2).__index__() == 2`，与 `ver[2]`（patch=5）结果一致，说明内容正确。docs/usage/access-parts-through-index.rst 中的 `class Index: __index__ → 0` → `ver[Index()] == 10` 同样正确。

### 3.2 slice 的 start/stop 同样支持 `__index__` 归一化（docstring + 索引文档）

```python
>>> ver[slice(IndexLike(0), IndexLike(3))]
(3, 4, 5)
>>> ver[slice(IndexLike(0), None, 2)]
(3, 5)
```

start/stop 经 `operator.index` 归一化、step 原样保留，与实现一致；docs 中 `slice(IndexBound(0), IndexBound(3)) → (10, 3, 2)` 正确。

### 3.3 负位置仍拒绝（docstring + 索引文档）

```python
>>> ver[-1]                    # IndexError: Version index cannot be negative
>>> ver[IndexLike(-1)]         # IndexError: Version index cannot be negative
>>> ver[slice(IndexLike(0), IndexLike(-1))]  # IndexError: Version index cannot be negative
```

负直接 int 下标、负 `__index__` 结果、负 slice 起止统一抛 `IndexError("Version index cannot be negative")`，与实现一致；索引文档既有 `ver[-2]` 负位置示例保持正确。

### 3.4 未新增其他功能、未改变负索引限制及既有行为

- 本轮说明更新仅新增 docstring 文本与索引文档段落，未修改 `__getitem__` 的运行时逻辑、异常消息与返回规则，未修改 `tests/test_index.py`、依赖或配置（`tests/test_index.py` 与 `.coveragerc`/`.pytest.ini` 均未改动，仅 docstring/文档变更）。
- 负索引限制未改变：`IndexError("Version index cannot be negative")` 消息与适用对象（直接 int、直接 `__index__`、slice 起止 int 与 `__index__` 归一化结果）不变；step 依旧豁免。
- 既有 int/bool/slice 语义（步长、缺省起止、单元素返回标量、越界与缺失部分 `IndexError("Version part undefined")`）保持不变。

## 4. 测试回归核验（tests/test_index.py，本轮未改动）

- 新增 `IndexLike`（仅 `__index__`）、`IndexAndIntLike`（`__index__`/`__int__` 冲突）、`IntOnly`（仅 `__int__`）三个自定义类型。
- 直接下标：`IndexLike(0..4)` 与相同 int 下标等价、`IndexAndIntLike` 以 `__index__` 优先、负 `IndexLike` 抛 IndexError、越界 `IndexLike` 抛 `Version part undefined`、`IntOnly()/1.5/"1"` 抛 TypeError。
- 切片：start/stop `__index__` 等价、step 透传、缺省 start/stop、单元素返回标量、负 step 保留、`__index__` 优先于 `__int__`、负 `__index__` 起止抛 IndexError、`IntOnly()/1.5/"0"/"2"` 起止抛 TypeError。
- 既有 int/bool/slice 用例**未删除、未跳过（无 skip/xfail）、未弱化**；`pytest.raises(match=...)` 断言保持；无真实外部服务（无网络/socket/subprocess 外呼）。

## 5. 依赖与不相关行为

- 依赖/构建配置未改（见第 1 节）；`pyproject.toml`、`uv.lock`、`tox.ini`、`.pytest.ini`、`setup.cfg`、`.coveragerc` 均未改动。
- `tests/test_compare.py` 未改，作为回归只读；`tests/test_index.py` 既有 int/bool/slice 用例未删除、未跳过、未弱化。
- 本轮仅执行本地 review 与 unit_test，不执行模拟编译、部署、功能测试、AB 或 CD。

## 6. 结论

改动仅落在允许范围（`src/semver/version.py`、`tests/test_index.py`、`changelog.d/513.feature.rst`、`docs/usage/access-parts-through-index.rst`），依赖与不相关行为未改，负索引限制保持，step/缺省起止/单元素规则未回归，仅 `__int__` 对象与非索引类型保持 TypeError 拒绝，缺失版本部分仍拒绝。docstring 与索引文档正确展示 `__index__` 与普通整数下标等价、slice start/stop 支持 `__index__` 归一化、负位置仍拒绝，未新增其他功能。`rule_review = passed`。
