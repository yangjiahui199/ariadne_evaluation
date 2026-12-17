# 本地 review：Version 下标与切片支持标准索引协议（__index__）及边界语义

- plan_id：`semver-index-protocol-multi`
- 阶段：`rule_review`
- attempt：`0005`
- review 范围：`.`（工作区根），对照基线 `artifacts/dev-flow/worktree/baseline.json`
- 结论：**passed**（范围合规、依赖未改、负索引限制保持、`__index__` 与普通整数等价、切片 start/stop 支持 `__index__`、仅 `__int__`/非索引类型仍 TypeError、缺失部分仍 IndexError）

## 1. 变更范围核验

`git status --porcelain` + `git diff --name-only`：

| 状态 | 文件 | 是否允许 |
| --- | --- | --- |
| modified | `src/semver/version.py` | 是（生产实现允许文件） |
| modified | `tests/test_index.py` | 是（测试允许文件） |
| added (untracked) | `changelog.d/503.bugfix.rst` | 是（changelog bugfix newsfragment） |

框架目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为运行框架/产物，非业务变更。

受保护文件核验（输出为空，均**未改动**）：

```
git diff --name-only -- pyproject.toml uv.lock setup.cfg tox.ini .pytest.ini \
  MANIFEST.in src/semver/__init__.py src/semver/_deprecated.py \
  src/semver/_types.py src/semver/cli.py src/semver/_converters.py tests/test_compare.py
```

依赖与构建配置未改。

## 2. 代码行为 review（src/semver/version.py:616-696）

改动：非 slice 下标与 slice 的 start/stop 统一用 `operator.index` 规范化；`None` 保持缺省；`step` 原样透传。

- **非 slice 下标**：`index = operator.index(index)` → `slice(index, index+1)`。int 返回自身，`__index__` 对象返回 `obj.__index__()`，行为与同整数下标一致。
- **slice 下标**：start/stop 非 `None` 时 `operator.index(...)` 规范化为 int，`None` 保持缺省语义，`step` 原样透传（`slice(start, stop, index.step)`）。与同整数起止切片结果一致。
- **负索引限制保持不变**：规范化后的负 start/stop（含 `__index__()` 返回负数）进入既有 `index.start < 0 or index.stop < 0` 检查 → 抛 `IndexError("Version index cannot be negative")`。负 step 不被该检查拦截，`[5:0:-2]` 等负 step 语义保持。
- **单元素与未定义规则保持不变**：`self.to_tuple()[index]` 切片、过滤 `None`、`len(part)==1` 返回单元素、空则抛 `IndexError("Version part undefined")` 的既有逻辑未改动。
- **仅 `__int__` 对象与其他非索引类型**：`operator.index` 只接受 int 或实现 `__index__` 的对象，不回退到 `__int__`；对 float/str/`None`/仅 `__int__` 对象在直接下标或切片 start/stop 位置均抛 `TypeError`。

## 3. 实测核验（本地 Python，PYTHONPATH="src"）

对 `Version.parse("1.2.3-rc.0+build.0")`（5 部分）与 `Version.parse("1.2.3")`（3 部分）逐项断言，全部通过：

- `v[Idx(i)] == v[i]`（i=0,3,4），`v[Idx(0):Idx(5)] == v[0:5]`，`v[Idx(0):Idx(5):2] == v[0:5:2]`，`v[None:Idx(5)] == v[0:5]`，`v[Idx(0):None] == v[0:5]`。
- `v[-1]`、`v[Idx(-1)]`、`v[Idx(-2):Idx(2)]`、`v[Idx(0):Idx(-2)]`、`v[slice(-2,2)]`、`v[slice(2,-2)]` 均抛 `IndexError("Version index cannot be negative")`。
- `IntOnly(0)`（仅 `__int__`）、`1.5`、`"0"`、`None` 作直接下标，以及 `slice(IntOnly(0),3)`、`slice(0,IntOnly(3))`、`slice(1.5,3)`、`slice(0,1.5)` 均抛 `TypeError`。
- `v2[Idx(3)]`、`v2[Idx(4)]`、`v2[slice(Idx(3),Idx(5))]`、`v2[3]`、`v2[4]`、`v2[slice(3,5)]` 均抛 `IndexError("Version part undefined")`。

结论：`ALL REVIEW SANITY CHECKS PASSED`。

## 4. 依赖与不相关行为

- 依赖/构建配置未改（见第 1 节）。
- `tests/test_compare.py` 未改（作为回归只读，收集 86 个用例）；`tests/test_index.py` 既有用例未删除/弱化，新增用例仅追加在文件末尾（收集 90 个用例，含新增 `__index__`/切片/`__int__` 边界用例）。
- `docs/usage/access-parts-through-index.rst` 未改动（该文档以整数/切片描述下标语义，`__index__` 对象经 `operator.index` 规范化为其返回整数，语义等价，无需更新）。
- 用户可见说明仅落在 `src/semver/version.py` 的 `__getitem__` docstring（`__index__` 等价、切片 start/stop 支持、负位置仍拒绝及兼容示例），未新增功能。

## 5. 结论

改动仅落在允许范围（`src/semver/version.py`、`tests/test_index.py`、`changelog.d/503.bugfix.rst`），依赖与不相关行为未改，负索引限制保持，`__index__` 与普通整数等价、切片 start/stop 支持 `__index__`，仅 `__int__`/非索引类型仍 TypeError、缺失部分仍 IndexError。`rule_review = passed`。
