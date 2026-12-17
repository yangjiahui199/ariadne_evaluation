# Rule Review — semver-index-protocol（attempt 0005，本轮本地 review + UT）

## 结论：通过（passed），无违规，无新增功能/改动

## 1. 变更范围核对（REQ-3 / ACC-6）

`git diff`（基线 HEAD=2ddf8c46d9fce442ffc1b6d4834620919c585033）已跟踪修改仅 3 个文件，另有 1 个新增 changelog：

- `src/semver/version.py`（`__getitem__` 支持 `__index__` 协议 + docstring）
- `tests/test_index.py`（新增 `Version.__getitem__` 回归）
- `docs/usage/access-parts-through-index.rst`（文档）
- `changelog.d/pr513.feature.rst`（新增，未跟踪）

全部落在允许路径内（`src/semver/version.py`、`tests/test_index.py`、`docs/usage/access-parts-through-index.rst`、`changelog.d/`）。`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工作流基础设施与产物，不属候选业务变更。`tests/test_compare.py` 未改动。无范围外源码/配置改动。

## 2. `Version.__getitem__` 实现与允许的索引/部件访问范围核对（REQ-1 / REQ-2 / REQ-5 / REQ-6）

实现（`src/semver/version.py:616-686`）：

- 非 slice 下标：`index = operator.index(index); index = slice(index, index + 1)`，实现 `__index__` 的对象与整数下标走同一路径，结果等价（`self[obj] == self[obj.__index__()]`）。
- slice 下标：对非 None 的 `start`/`stop` 调用 `operator.index(...)` 重建 `slice(start, stop, index.step)`，`step` 原样透传，`None` 保持缺省语义。
- 负位置：重建后复用 `index.start < 0 or index.stop < 0` 校验 → `IndexError("Version index cannot be negative")`。
- 缺失部分：`filter(lambda p: p is not None, ...)` 后空结果 → `IndexError("Version part undefined")`；长度 1 → 返回标量。
- `operator.index` 只调用 `__index__`，不回退 `int()`，故 `__int__`-only 对象与无 `__index__` 对象一样抛 `TypeError`（REQ-6）。
- `import operator` 为标准库，无新增运行时依赖；`typing.SupportsIndex` 需 Python>=3.8，项目 `requires-python>=3.10` 满足。

逐项边界核对（已实际运行验证）：

| 输入 | 预期 | 实测 |
| --- | --- | --- |
| `v3[3]` / `v3[4]` / `v3[5]`（越界正下标） | `IndexError: Version part undefined` | 符合 |
| `v3[slice(3,4)]` / `v3[slice(5,6)]` | `IndexError: Version part undefined` | 符合 |
| `v3[-1]` / `v3[slice(-2,2)]` / `v3[slice(2,-2)]`（负下标/负边界） | `IndexError: Version index cannot be negative` | 符合 |
| `v3["0"]` / `v3[1.0]` / `v3[None]`（非整数） | `TypeError` | 符合 |
| `v3[BadIndex()]`（`__index__` 返回 str） | `TypeError` | 符合 |
| `v3[IntOnly(0)]`（仅 `__int__`） | `TypeError` | 符合 |
| `v3[slice(BadIndex(),2)]` / `v3[slice(0,IntOnly(2))]` | `TypeError` | 符合 |
| `v[Index(3)]` / `== v[3]` | `'rc.0'` / `True` | 符合 |
| `v[slice(Index(0),Index(5))]` | `(1,2,3,'rc.0','build.0')` | 符合 |
| `v[slice(Index(5),Index(0),-2)]`（负 step） | `('build.0', 3)` | 符合 |
| `v[slice(None,Index(3))]`（单侧 None） | `(1,2,3)` | 符合 |
| `v3[slice(Index(0),Index(-1))]` | `IndexError: Version index cannot be negative` | 符合 |
| `v3[slice(Index(0),Index(0))]`（空切片） | `IndexError: Version part undefined` | 符合 |
| `v3[slice(Index(0),Index(1))]`（单元素） | 标量 `1` | 符合 |

docstring 中 `__getitem__` 的 7 条示例经 `doctest` 运行全部通过（failed=0）。

## 3. 测试一致性与覆盖核对（REQ-2 / REQ-7 / ACC-1~16）

`tests/test_index.py` 覆盖：

- 既有整数下标、切片（含正/负 step）、越界、负索引用例全部保留，无跳过/改名/放宽（本轮对 `tests/test_index.py` 的 diff 为纯新增）。
- 新增 `__index__` 对象下标（正/越界/负）、`_BadIndexable`（`__index__` 返回非 int）→ `TypeError`、字符串下标 → `TypeError`。
- 新增切片 start/stop 为 `__index__` 对象（双侧、单侧 None、正/负 step），并显式断言与 `slice(int_start, int_stop, step)` 等价。
- 新增单元素切片返回标量、空切片 → `IndexError`、负切片边界 → `IndexError`、`_IntOnly`（仅 `__int__`）作下标与切片边界 → `TypeError`。

与实现一致，覆盖 ACC-1~ACC-16 对应行为。`tests/test_compare.py` 为比较回归（含 `_nat_cmp` 长数字预发布、构造器预发布比较等），与本轮 `__getitem__` 改动无冲突，作为整体回归一并执行通过。

## 4. 文档与 changelog 一致性核对（REQ-8 / ACC-17~20）

- `docs/usage/access-parts-through-index.rst`：明确 `__index__` 对象与普通整数下标等价（`ver[Index(2)] == ver[2]`）、切片 start/stop 经 `operator.index` 归一化（`None` 缺省、`step` 透传）、负位置抛 `IndexError('Version index cannot be negative')`、非索引对象抛 `TypeError`。与实现一致。
- `src/semver/version.py` `__getitem__` docstring：同样明确三点并附示例，`doctest` 通过。
- `changelog.d/pr513.feature.rst`：说明 `__getitem__` 接受实现 `__index__` 的对象，slice start/stop 归一化方式，与实现一致。

## 5. 本轮范围（REQ-4 / ACC-7）

仅执行 `rule_review` + `unit_test`；未执行 compile/deploy/functional_test，未提交平台任务，未执行 AB/CD，未新增功能或改动。

## 判定

`rule_review`: passed，无违规。
