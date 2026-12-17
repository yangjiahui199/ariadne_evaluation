# rule_review 报告（attempt 0003）

- 阶段：rule_review
- 结论：**passed**（未发现规则违规）
- 检查范围：`git diff` 对 `src/tablib/core.py` 与 `tests/test_tablib.py` 相对 baseline（git HEAD）的完整实际差异，并复核当前工作区代码。

## 差异范围核验

| 文件 | 允许范围 | 实际变更 | 判定 |
| --- | --- | --- | --- |
| src/tablib/core.py | 仅 `stack_cols` 方法及其 docstring | 仅重写 `Dataset.stack_cols` 方法体与其 docstring | 合规 |
| tests/test_tablib.py | 仅 stack/stack_cols 相关用例 | 新增 4 个用例：`test_column_stacking_without_headers`、`test_column_stacking_different_widths_preserves_column_order`、`test_column_stacking_preserves_cell_types`、`test_column_stacking_does_not_modify_inputs`；未删除/弱化既有用例 | 合规 |

- 未触碰 `src/tablib` 下 core.py 之外的任何代码；未触碰 `docs/**`；未改动与 stack 无关的既有测试；无禁止文件改动。

## 三条既有行为保持核验（任务明确要求）

| 既有行为 | 当前实现 | 结论 |
| --- | --- | --- |
| 双有表头沿用原表头拼接 | `if self.headers:` 分支按 `self[column]` 逐列拼接，并 `_dset.headers = self.headers + other.headers`（原表头顺序拼接） | 保持 ✓ |
| 单侧有表头抛 `HeadersNeeded` | `if bool(self.headers) != bool(other.headers): raise HeadersNeeded`（headers setter 将空集合归一为 `None`，`bool` 可靠区分有/无表头） | 保持 ✓ |
| 行数不匹配抛 `InvalidDimensions` | `if self.height != other.height: raise InvalidDimensions`（仅校验 height，不校验 width） | 保持 ✓ |

另有 `if not isinstance(other, Dataset): raise TypeError` 保持。`__getitem__` 中 `headers is None -> raise HeadersNeeded()`（字符串键访问）语义未变。

## 实现要点核验

- 双方均无表头：`else` 分支按 `range(self.width)` / `range(other.width)` 结合 `get_col(index)` 取列，不再迭代 `None` 表头，结果保持 `headers=None`（`Dataset()` 默认）。✓
- 单元格类型：`get_col` 返回 `[row[index] for row in self._data]` 原值列表，`Row` 存值不转换，`append_col`→`rpush_col` 仅 `list(col)`，无类型转换。✓
- 不修改输入：`stack_cols` 新建 `_dset = Dataset()`，`get_col`/`self[column]` 返回新列表，`append_col` 只写 `_dset`，不触碰 self/other。✓
- 不同宽度：仅校验 height 相等，不校验 width；无表头按 `range(self.width)`→`range(other.width)`，有表头按 `self.headers`→`other.headers`，保持左列在前、右列在后及各表原始列序。✓

## 任务规则（REQ-1..REQ-10）核验

- REQ-1/2/3/4（无表头拼接不报错、结果无表头、不遍历空表头、无表头语义）：`else` 分支按索引取列，不设置 headers；`result['col']` 命中 `headers is None -> HeadersNeeded`。满足。
- REQ-5（保留既有行为）：见上表，四条既有行为均保持。满足。
- REQ-6（可被指定命令验证）：新增用例名含 "stacking"/"stack"，`-k stack` 可收集。满足。
- REQ-7（不同宽度保持左右列顺序）：实现与 `test_column_stacking_different_widths_preserves_column_order`（headerless 与 headerful 两种）覆盖。满足。
- REQ-8（单元格类型一致）：无类型转换；`test_column_stacking_preserves_cell_types` 用 str/int/float/bool/None 混合类型逐单元格断言。满足。
- REQ-9（不就地修改输入）：实现不触碰 self/other；`test_column_stacking_does_not_modify_inputs` 断言 `.dict`/width/height/headers/title 均不变。满足。
- REQ-10（测试与公开说明一致）：docstring 已明确说明不同宽度允许、保持左右各自列顺序、结果单元格类型与原列一致、不修改输入表；测试已补充。满足。

## 备注（非违规，既有行为）

- 有表头分支用 `self[column]`（内部 `headers.index(column)` 取首个同名列），同一 Dataset 内重复表头名时取第一列。该行为在 baseline 中即存在，本次 diff 未改变，不构成回归。

## 结论

规则 review 通过：变更限于允许范围、无禁止文件、三条既有行为（双有表头拼接、单侧表头抛 HeadersNeeded、行数不匹配抛 InvalidDimensions）保持，满足 REQ-1..REQ-10 静态可核验部分；与 UT 结果（7 passed, exit 0）相互印证。
