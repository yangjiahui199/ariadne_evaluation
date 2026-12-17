# rule_review 报告（attempt 0002）

- 阶段：rule_review
- 结论：**passed**（未发现规则违规）
- 检查范围：`src/tablib/core.py` 与 `tests/test_tablib.py` 相对 baseline 的完整差异（`git diff` 实际输出）

## 差异范围核验

| 文件 | 允许 | 变更内容 | 判定 |
| --- | --- | --- | --- |
| src/tablib/core.py | 仅 stack_cols 及其 docstring | 仅重写 `Dataset.stack_cols` 方法体与其 docstring | 合规 |
| tests/test_tablib.py | 仅 stack/stack_cols 相关用例 | 新增 4 个用例：`test_column_stacking_without_headers`、`test_column_stacking_different_widths_preserves_column_order`、`test_column_stacking_preserves_cell_types`、`test_column_stacking_does_not_modify_inputs`；未删除/弱化既有用例 | 合规 |

- 未触碰 `src/tablib` 下 core.py 之外的任何代码；未触碰 docs/**；未触碰与 stack 无关的既有测试。无禁止文件改动。

## 实现要点核验

- 表头一致性检查由 `if self.headers or other.headers: if not ...` 改为 `if bool(self.headers) != bool(other.headers)`：语义等价（`headers` setter 将空集合归一为 `None`，否则为非空 list，故 `bool` 可靠区分有/无表头），仅一方有表头时抛 `HeadersNeeded`。✓
- 双方均有表头：保留 `for column in self.headers: _dset.append_col(col=self[column])` 并按 `_dset.headers = self.headers + other.headers` 设置表头；`if self.headers` 分支下两者均为非空 list，`+` 安全（原 try/except 可安全移除）。✓
- 双方均无表头：新增 `else` 分支，按 `range(self.width)` / `range(other.width)` 结合 `get_col(index)` 取列，不再迭代 `None` 表头，结果保持 `headers=None`。✓
- 单元格类型：`get_col` 返回 `[row[index] for row in self._data]` 原值列表；`Row` 存值不转换；`_clean_col` 仅 `list(col)`。拼接无类型转换。✓
- 不修改输入：`stack_cols` 新建 `_dset = Dataset()`，`get_col`/`self[column]` 返回新列表，`append_col` 仅改 `_dset`，不触碰 self/other。✓

## 任务规则（REQ-1..REQ-10）核验

- **REQ-1（无表头同行数拼接不报错）**：`else` 分支按列索引取列，无 `None` 迭代。满足。
- **REQ-2（结果仍无表头）**：无表头分支不设置 `_dset.headers`，`Dataset()` 默认 `headers=None`。满足。
- **REQ-3（不遍历空表头）**：无表头路径只用 `get_col(index)`，无 `for column in self.headers`、无 `self.headers + other.headers`。满足。
- **REQ-4（无表头语义）**：`result['col']` 经 `__getitem__` 命中 `self.headers is None -> raise HeadersNeeded()`；整数索引返回数据行。测试覆盖。满足。
- **REQ-5（保留既有行为）**：有表头分支/HeadersNeeded/TypeError/InvalidDimensions 语义均保留。满足。
- **REQ-6（可被指定命令验证）**：新增用例名含 "stacking"/"stack"，`-k stack` 收集到 7 个用例。满足。
- **REQ-7（不同宽度保持左右列顺序）**：无表头按 `range(self.width)`→`range(other.width)` 顺序取列；有表头按 self.headers→other.headers 顺序。测试覆盖 headerless 与 headerful 两种。满足。
- **REQ-8（结果单元格类型与输入一致）**：见实现要点，无类型转换。测试用 str/int/float/bool/None 混合类型逐单元格断言。满足。
- **REQ-9（不就地修改输入）**：实现不触碰 self/other；测试记录前后 `.dict`/width/height/headers/title 并断言一致。满足。
- **REQ-10（测试与公开说明）**：docstring 已更新，明确说明不同宽度允许、保持左右各自列顺序、结果单元格类型与原列一致、不修改输入表；测试已补充。满足。

## 备注（非违规，既有行为）

- 有表头分支使用 `self[column]`（内部 `headers.index(column)` 取首个同名列），同一 Dataset 内重复表头名时会取第一列。该行为在 baseline 中即存在，本次 diff 未改变，不构成回归。

## 结论

规则 review 通过：变更限于允许范围、无禁止文件、满足 REQ-1..REQ-10 静态可核验部分；与 UT 结果（7 passed, exit 0）相互印证。
