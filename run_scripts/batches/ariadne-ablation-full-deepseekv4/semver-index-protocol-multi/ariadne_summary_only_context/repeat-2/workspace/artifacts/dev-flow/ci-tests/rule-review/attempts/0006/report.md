# rule_review — 本地审查报告（attempt 0006，完整候选复核）

## 审查目标与范围

本轮 rule_review 对交付候选的**完整累计差异**（相对 baseline `d447b0e0…`）进行复核，覆盖
`Version.__getitem__` 的代码改动与边界行为、`tests/test_index.py` 回归测试、
`docs/usage/access-parts-through-index.rst` 与 `changelog.d/503.feature.rst` 的一致性。
范围仅限本地 review 与指定 UT，不执行模拟编译、部署、功能测试、AB 或 CD。

完整候选由实现记录 `changes.jsonl` 的 `001→005` 累计而成（source.json 的
`review_manifest_diff` 与 git 工作区差异一致）：

- added: `changelog.d/503.feature.rst`
- changed: `src/semver/version.py`、`tests/test_index.py`、`docs/usage/access-parts-through-index.rst`

> 说明：attempt 0005 仅复核了末次增量 `005`（docstring），并据此给出「仅文档、无逻辑/行为/测试改动」
> 的结论；本 attempt 0006 按用户要求对**累计候选**（含 001–004 的 import/逻辑/测试改动与 005 的
> docstring）完整复核。

## 一、`src/semver/version.py` 代码改动核对

### 1.1 差异明细（相对 HEAD/baseline）

1. 新增 `import operator`（用于 `operator.index`）。
2. `from typing import (…)` 新增 `SupportsIndex`。
3. `__getitem__` 签名 `Union[int, slice]` → `Union[int, slice, SupportsIndex]`。
4. 方法体：
   - 非 slice 下标：先 `operator.index(index)` 再 `slice(index, index + 1)`（原为 `isinstance(index, int)`）。
   - slice 分支：对非 `None` 的 `start`/`stop` 分别 `operator.index(...)` 构造新 slice，`step` 原样透传。
   - 负值检查：移除冗余 `isinstance(index, slice)` 守卫并加括号，逻辑等价（此时 `index` 必为 slice）。
5. docstring：错字修正（`the part  requested`→`the part requested`）+ 三点说明与兼容性示例 + TypeError/IndexError 边界说明。

### 1.2 边界行为逐条核对（与实现一致、正确）

| 输入 | 行为 | 结论 |
| --- | --- | --- |
| 普通 int 下标 `ver[0..4]` | `operator.index(int)` 恒等，等价旧逻辑 | 一致 |
| 负 int 下标 `ver[-1]` | 转 `slice(-1,0)` → 负值检查抛 `IndexError: Version index cannot be negative` | 一致 |
| slice（int 边界、`None` 边界、缺省起止） | 仅归一化 start/stop，`None`/缺省与 `step` 原样保留 | 一致 |
| 负步长切片 `ver[5:0:-2]` | step 不参与负值检查，`to_tuple()[5:0:-2]` 返回 `("build.0", 3)` | 与旧逻辑一致（旧逻辑亦不拒绝负 step） |
| 单元素切片 `ver[0:1]` | 过滤后 len==1 返回标量 `1` | 一致（单元素返回语义保留） |
| 越界/缺失 `ver[3]`、`ver[slice(3,4)]` | 过滤 `None` 后空 → `IndexError: Version part undefined` | 一致 |
| `__index__` 对象下标 `ver[Index(i)]` | `operator.index` 取整数，等价 `ver[i]` | 新增、正确 |
| `__index__` 对象切片边界 `ver[slice(Index(a),Index(b))]` | 逐边界 `operator.index`，等价 `ver[slice(a,b)]` | 新增、正确 |
| `__index__` 返回负数 `ver[Index(-1)]`、`ver[slice(Index(-2),2)]` | 转换后为负 → 抛 `IndexError: Version index cannot be negative` | 正确 |
| 非索引类型 `ver["0"]`、`ver[3.0]`、`ver[IntOnly()]` | `operator.index` 抛 `TypeError` | 正确（旧逻辑对 str/float 曾误抛 `AttributeError`，本次修正为协议语义的 `TypeError`） |
| `__int__`-only 切片边界 `ver[slice(IntOnly(),2)]` | `operator.index` 抛 `TypeError` | 正确 |

### 1.3 结论

- 转换严格限定为 `__index__` 协议（`operator.index`），绝不退化为 `int()`，符合要求。
- int/slice 既有返回语义、单元素返回、步长、负值/越界/缺失异常均保持不变。
- 修正了一处旧边界缺陷：非索引类型由误抛 `AttributeError` 修正为协议语义的 `TypeError`。
- 代码改动正确、最小、无越权目录、无无关改动。

## 二、`tests/test_index.py` 回归测试一致性

新增 `Index`/`IntOnly`/`IndexAndInt` 类及用例，覆盖：
- 单下标 `__index__` 等价性（`Index(i) == ver[i]`，i=0..4）与负值/越界错误路径；
- 切片 start/stop `__index__` 等价性、步长、`None` 起点、缺省终点、单元素返回；
- 仅 `__int__`（IntOnly）与非索引类型（str/float）抛 `TypeError`；
- `IndexAndInt`（`__index__`=1/`__int__`=0）证明仅经 `__index__` 转换；
- 负切片边界与缺失部分抛 `IndexError`。

既有 int/slice 用例（`test_version_info_should_be_accessed_with_index/slice_object`、
`test_version_info_should_throw_index_error(_when_negative_index)`）未删除、未弱化、未跳过。
`tests/test_compare.py` 为只读回归输入，未修改。测试与代码改动一致、真实可执行。

## 三、文档一致性

- docstring 三点说明（`__index__` 等价、切片 start/stop 支持、负位置拒绝）与代码行为逐条一致；
- `docs/usage/access-parts-through-index.rst` 的 `__index__`/切片/`TypeError`/`IndexError` 说明与示例一致；
- `changelog.d/503.feature.rst` 措辞与实现一致，未直接改写 `CHANGELOG.rst`。

## 四、范围与无关改动

- 业务变更仅触及 worktree `scope.json` 枚举的四类路径：`src/semver/version.py`、
  `tests/test_index.py`、`docs/usage/access-parts-through-index.rst`、`changelog.d/`。
- 未触碰受保护路径（`artifacts/`、`.ariadne/`、`.git/` 等）与 `CHANGELOG.rst`。
- 除 `__getitem__` 索引协议修复及其测试/文档/changelog 外，未引入新功能或无关改动。
- 透明度备注：当前 `plan.json` 已收窄为「仅文档（REQ-9，REQ-1..8 置 inactive）」并称
  `operator.index` 行为「已实现且保持不变」；但 baseline（git HEAD）并不包含该行为，完整候选
  （changes 001–005）才落地了 import/逻辑/测试实现。本 attempt 按用户要求对累计候选完整复核。

## 结论

`Version.__getitem__` 的代码改动与边界行为正确、最小且与任务一致；测试与文档一致；
除索引协议必要修复外未引入新功能或无关改动。rule_review **通过**。
