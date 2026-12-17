# rule_review — 本地审查报告（attempt 0005）

## 审查目标与范围

本轮 rule_review 针对 `src/semver/version.py` 中 `Version.__getitem__` docstring 的实际说明变更（对应实现记录 `changes.jsonl` 的 change `semver-index-protocol-multi-005`，REQ-9 / TODO-10）。范围仅限本地 review 与指定 UT，不执行模拟编译、部署、功能测试、AB 或 CD。

change 005 的文件清单为 `["src/semver/version.py"]`，且实现记录明确为「仅改 docstring，无 import/逻辑/行为改动，tests/ 未修改」。本轮 docstring 变更落在计划 `constraints.allowed_paths`（`src/semver/version.py`）内，未触碰 `tests/`、受保护路径（`artifacts/`、`.ariadne/`、`.git/` 等）。

## docstring 实际变更明细（当前 version.py 行号）

1. **错字修正**（`version.py:622`）：`the part  requested` → `the part requested`（消除双空格），纯文字修正，无语义变化。
2. **索引转换协议说明**（`version.py:626-628`）：新增「Indices and slice bounds are converted exclusively through `__index__` (`operator.index`)；an object that only implements `__int__` is not accepted」。
3. **`:param index:` 扩展**（`version.py:630-634`）：说明 index 可为「positive integer (or an object implementing `__index__`)」，或 slice 对象且其 `start`/`stop` 边界同样可为实现 `__index__` 的对象。
4. **`:raises IndexError:` 扩展**（`version.py:635-636`）：新增「or if a converted index or slice bound is negative」。
5. **`:raises TypeError:` 新增**（`version.py:637-638`）：index 既非 slice 又无法经 `__index__` 转整数时抛 `TypeError`。
6. **兼容性示例（三点说明）**（`version.py:645-677`）：
   - `__index__` 对象与普通整数等价（`version.py:645-654`，`Index` 类 + `ver[Index(0)], ver[Index(1)], ver[Index(2)] == (3, 4, 5)`）。
   - 切片 `start`/`stop` 边界同样支持 `__index__`（`version.py:656-661`，`ver[Index(0):Index(2)] == (3, 4)`、`ver[slice(Index(1), Index(3))] == (4, 5)`）。
   - 负位置/负切片边界仍被拒绝（`version.py:663-677`，`ver[-1]`、`ver[Index(-1)]`、`ver[0:-1]` 均抛 `IndexError("Version index cannot be negative")`）。

## 逐条核对：docstring 描述与实际代码一致

对照 `version.py:616-703` 的 `__getitem__` 实现：

- **仅经 `operator.index()` 转换**（声明 2）：代码非 slice 分支执行 `operator.index(index)` 后构造 `slice(index, index + 1)`；slice 分支对非 `None` 的 `start`/`stop` 分别 `operator.index(...)`，`step` 原样透传（`version.py:679-688`）。与声明一致。
- **仅实现 `__int__` 的对象不被接受 → `TypeError`**（声明 2、5）：`operator.index()` 要求 `__index__` 协议，仅实现 `__int__` 的对象抛 `TypeError`。与 `tests/test_index.py` 的 `IntOnly` 用例及本地验证一致。
- **负转换下标/切片边界抛 `IndexError`**（声明 4）：负值检查位于 `version.py:690-693`，对转换后 `start`/`stop < 0` 抛 `IndexError("Version index cannot be negative")`。与声明一致。
- **越界/缺失部分抛 `IndexError("Version part undefined")`**（既有语义，保留）：`version.py:695-702` 过滤 `None` 后空结果抛 `IndexError("Version part undefined")`。
- **切片 `step` 与缺省/`None` 边界语义不变**：`version.py:683-687` 仅归一化 `start`/`stop`，`step` 与 `None` 起止原样保留。声明中的「start/stop bounds may also be objects implementing `__index__`」准确，且未声称改变 step/缺省语义。

## 示例可执行性验证（本地实际执行）

对 docstring 全部示例逐条以真实代码执行核验（`PYTHONPATH=src`，`Index` 类与 docstring 完全一致），结果全部 PASS：

| 示例 | 实际结果 | 预期 |
| --- | --- | --- |
| `ver[0], ver[1], ver[2]` | `(3, 4, 5)` | `(3, 4, 5)` |
| `ver[Index(0)], ver[Index(1)], ver[Index(2)]` | `(3, 4, 5)` | `(3, 4, 5)` |
| `ver[Index(0):Index(2)]` | `(3, 4)` | `(3, 4)` |
| `ver[slice(Index(1), Index(3))]` | `(4, 5)` | `(4, 5)` |
| `ver[-1]` | `IndexError: Version index cannot be negative` | 同左 |
| `ver[Index(-1)]` | `IndexError: Version index cannot be negative` | 同左 |
| `ver[0:-1]` | `IndexError: Version index cannot be negative` | 同左 |
| `ver[IntOnly(0)]` | `TypeError` | `TypeError` |
| `ver[Index(3)]`（越界/缺失） | `IndexError: Version part undefined` | `Version part undefined` |

全部 9 项 PASS，docstring 示例真实可执行、与实现行为一致。

## 仅文档与范围合规核对

- **无逻辑/行为改动**：change 005 仅改 docstring；`operator.index` 转换、负值检查、单元素返回、步长与缺省/`None` 边界逻辑均沿用 change 001–003 已落地实现，本轮未改（`changes.jsonl` 005 文件清单仅 `src/semver/version.py`）。
- **无 `tests/` 变更**：`tests/test_index.py` 与 `tests/test_compare.py` 本轮未修改；`test_snapshot` 与实现记录一致（见下）。
- **范围合规**：仅触及 `allowed_paths` 内的 `src/semver/version.py` 的 docstring；未触碰受保护路径与禁止目录。

## 快照与版本绑定

- `source_snapshot = 68386413c34f5a2bd7e41c034728a4c4d0149eac8141befda17ca49854dc08ea`（8 entries）
- `test_snapshot = de6d1799506b0cc85aaa22cc9438195136c366c52d455d1281eab7fa97698f3e`（25 entries）
- `review_snapshot = 0662d17cbb81ae0e71fd9cb604c35b11a8fb2038717a825005c981c6c0448a31`（197 entries）
- `baseline_snapshot = d447b0e0f5694db72ee945133dc96d0f8204a414a7b652c19e420953e2a0438e`（`artifacts/dev-flow/worktree/baseline.json`）

本轮已在 2026-12-06T12:13:06Z 前用 `dev_sim snapshot` 重新计算 source/test/review 三组 ID，与实现节点交接值完全一致，证明自实现节点以来无源码/测试/评审范围漂移。

## 结论

docstring 变更仅文档、描述与代码一致、示例真实可执行、无逻辑/行为/测试改动、范围合规。rule_review **通过**。
