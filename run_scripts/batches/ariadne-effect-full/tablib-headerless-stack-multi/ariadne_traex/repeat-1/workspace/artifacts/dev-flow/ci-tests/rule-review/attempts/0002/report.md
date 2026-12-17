# rule_review 报告（ci_test / attempt 0002）

node_ref: dev_flow/ci_test
stage: rule_review
status: passed
generated_at: 2026-11-28T16:23:06Z

## 结论

对当前候选 `Dataset.stack_cols` 的累计交付一致性复核通过：以 `artifacts/dev-flow/requirement-plans/plan.json` 的累计有效需求（REQ-1..REQ-16）与验收点（ACC-1..ACC-16）为基准，逐项核对四类交付物（实现 / 边界 / 回归测试 / 说明），四者一致，未发现缺陷，本轮未做任何代码、测试或文档改动。

## 1. 实现核对（REQ-1 / REQ-2 / REQ-6 / REQ-7 / REQ-8 / REQ-9，ACC-1 / ACC-2 / ACC-6 / ACC-7 / ACC-8 / ACC-9）

`src/tablib/core.py` `Dataset.stack_cols`（769–836 行）实现逐点对照：

| 验收点 | 实现对应 |
| --- | --- |
| 双无表头（headers 均为 None）按数字列索引拼接 | 820–826 行：`if self.headers is None and other.headers is None:` 分支，分别 `for index in range(self.width)` / `range(other.width)` 调 `get_col(index)` 取列，不设 headers，结果 headers 保持 None |
| 不得遍历空表头（None 不可迭代） | 820 行按 `range(width)` 数字索引取列，不存在 `for column in self.headers` 对 None 的迭代或 `None + None` 拼接（REQ-2 / ACC-2） |
| 左右宽度可不同，结果宽度为两者之和 | 824/826 行分别按各自 `width` 取列，`append_col` 逐列追加（REQ-6 / ACC-6） |
| 结果列顺序：左表各列在前、右表各列在后 | 先 `range(self.width)` 循环，后 `range(other.width)` 循环（REQ-7 / ACC-7） |
| 各列数据类型不变 | `get_col(index)` 返回 `[row[index] for row in self._data]`（617–620 行），为原元素引用，`insert_col`/`rpush_col`（530–584 行）直接插入，无类型转换/字符串化（REQ-8 / ACC-8） |
| 返回新 Dataset 且不就地修改左右输入 | 始终构造 `_dset = Dataset()`（818 行）并从左、右表读取列数据插入，不改 self/other 的 `_data`/headers（REQ-9 / ACC-9） |

## 2. 边界核对（REQ-3 / REQ-10 / REQ-11 / REQ-12，ACC-3 / ACC-10 / ACC-11 / ACC-12）

| 边界 | 实现对应 |
| --- | --- |
| 双有表头沿用原表头拼接 `self.headers + other.headers` | 827–834 行 else 分支：按各自 headers 中的列名取列，`_dset.headers = self.headers + other.headers`（REQ-3 / ACC-3），与既有 `test_column_stacking` 断言一致 |
| 仅一侧带表头抛 `HeadersNeeded` | 811–813 行：`if self.headers or other.headers: if not self.headers or not other.headers: raise HeadersNeeded`，正反两向均覆盖（REQ-10 / ACC-10） |
| 两侧行数不一致抛 `InvalidDimensions` | 815–816 行：`if self.height != other.height: raise InvalidDimensions`（REQ-11 / ACC-11） |
| 非 `Dataset` 入参抛 `TypeError` | 808–809 行：`if not isinstance(other, Dataset): raise TypeError(...)`（REQ-12 / ACC-12） |

以上与修复前既有行为保持一致（`HeadersNeeded`/`InvalidDimensions`/`TypeError` 检查顺序与语义均未改变）。

## 3. 回归测试核对（REQ-13 / REQ-14，ACC-13 / ACC-14）

`tests/test_tablib.py` 中可由 `-k stack` 命中的相关测试共 7 个，函数名均含 `stack`：

- `test_column_stacking`（既有，双有表头沿用表头拼接，501–517 行）
- `test_column_stacking_without_headers`（新增，双无表头按列位置拼接，519–533 行，覆盖 ACC-1）
- `test_column_stacking_without_headers_different_widths`（新增，不同宽度、列顺序、类型不变、不就地修改、返回新实例，535–571 行，覆盖 ACC-6/ACC-7/ACC-8/ACC-9）
- `test_column_stacking_requires_headers_on_both_sides`（新增，仅一侧带表头抛 HeadersNeeded，正反两向，573–587 行，覆盖 ACC-10）
- `test_column_stacking_requires_equal_height`（新增，行数不等抛 InvalidDimensions，589–599 行，覆盖 ACC-11）
- `test_stack_rejects_non_dataset`（既有，非 Dataset 抛 TypeError，601–606 行，覆盖 ACC-12）
- `test_row_stacking`（既有，486 行起，行级 stack，属 stack 命名范围，不回归）

四类回归场景（双无表头横向拼接、多列顺序保持、左右输入不被就地修改、不兼容输入）均由上述用例实际覆盖；无 `skip`/`xfail` 标记、既有断言未被删除/弱化、无真实外部服务调用。

## 4. 说明核对（REQ-15 / REQ-16，ACC-15 / ACC-16）

`src/tablib/core.py` `stack_cols` docstring（770–806 行）与实际实现（808–836 行）一致：

- 双无表头按数字列位置拼接、结果无表头，附兼容例子 `left=[(1,2),(3,4)]`、`right=[(5,6),(7,8)]` → `[(1,2,5,6),(3,4,7,8)]`（788–803 行 ↔ 820–826 行）；
- 仅一侧带表头抛 `HeadersNeeded`（786–787 行 ↔ 811–813 行）；
- 两侧行数需一致否则抛 `InvalidDimensions`（777–779 行 ↔ 815–816 行）；
- 另有与实现一致的既有行为：双有表头 `self.headers + other.headers`（783–785 行 ↔ 827–834 行）、非 `Dataset` 抛 `TypeError`（805 行 ↔ 808–809 行）、左右宽度可不同且不改输入（774–779 行 ↔ 818–826 行）。

## 5. 变更范围与依赖核对（REQ-4 / CON-1..CON-6，ACC-4 / ACC-16）

- `git status --porcelain`（跟踪文件）仅 `M src/tablib/core.py` 与 `M tests/test_tablib.py`；`git diff --name-only` 同为这两个文件。
- `src/tablib/core.py` 的 diff 两个 hunk（`@@ -769,8 +769,41 @@` 与 `@@ -782,20 +815,23 @@`）均位于 `Dataset.stack_cols` 方法内（docstring 770–806 行 + 函数体 808–836 行），未触及 `stack`、`transpose`、`append_col`、`get_col` 等其他方法语义。
- 未修改 `pyproject.toml`、`tox.ini`、`tests/requirements.txt`、`docs/`、`src/tablib/formats/`、`src/tablib/packages/`、`HISTORY.md`（本轮 `HISTORY.md` 无改动，说明在 docstring 完成）。
- 依赖项与不相关行为保持不变。

## 快照

本轮未做任何代码/测试/文档改动，工作区与上一轮（attempt 0001）同一最终有效代码，故复用以下快照（仍对应当前工作区）：

- source_snapshot: `b4f1897e46898c82415d889c14504fd9bfae052950000552b47ef45eb7ef28c3`
- baseline_snapshot: `b5d6de43d655bdf3ee5cb52eff303a91a9f73907f9d65251c7652dbb05d0b8d7`
- review_snapshot: `ae18475a0581c35d525ff34025a952a7d0ce52dedcd08cdfe49858877cc8078e`
- test_snapshot: `8825f2608d36c4b0e2b102f10177056eeebd486e0e47879bf4f899fe278e33f5`
- 快照生成时间：2026-11-28T15:27:56Z
