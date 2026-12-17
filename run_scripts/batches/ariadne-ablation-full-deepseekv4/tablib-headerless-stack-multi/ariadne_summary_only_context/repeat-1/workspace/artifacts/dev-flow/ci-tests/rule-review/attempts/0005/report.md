# rule_review 报告（attempt 0005）

- 阶段：rule_review
- 结论：**passed**（未发现规则违规、未发现需修复的真实缺陷）
- 审查对象：`Dataset.stack_cols` 交付的完整工作区变更（相对 git HEAD 基线）：`src/tablib/core.py`（stack_cols 实现 + docstring）与 `tests/test_tablib.py`（新增/扩展回归用例）。

## 范围核验（变更文件与允许范围）

| 检查项 | 结果 |
| --- | --- |
| 变更文件集合 | 仅 `src/tablib/core.py`、`tests/test_tablib.py`（`git status` 无其它已跟踪文件变更）。 |
| 是否触碰禁止文件（HISTORY.md / docs/** / 其它公开文档） | 否。TODO-9 为 not_required，未改动。 |
| core.py 变更是否仅限 `Dataset.stack_cols` | 是。`git diff` 仅一处 hunk，位于 `stack_cols` 方法（含其 docstring）。 |
| 是否删除/跳过/弱化既有用例 | 否。既有 `test_column_stacking`、`test_row_stacking`、`test_stack_rejects_non_dataset` 均保留，断言未被放松。 |
| 是否使用真实外部服务 | 否。全部测试数据本地内存构造，无网络/外部依赖。 |

说明：工作区 diff 同时包含实现阶段（无表头拼接实现 + 测试）与本次文档更新（docstring 四点说明 + 兼容示例），对应 plan.md 中 REQ-1..REQ-13 的既有行为基线与 REQ-14..REQ-17 的文档/验证需求；本次 review 对全部变更逐项核对，未发现越出允许文件范围的改动。

## 实现改动核验（REQ-1..REQ-13 行为）

| # | 项 | 实现 | 判定 |
| --- | --- | --- | --- |
| 1 | 非 Dataset 抛 TypeError | `if not isinstance(other, Dataset): raise TypeError` | 正确 ✓ |
| 2 | 仅一方有表头抛 HeadersNeeded | `if bool(self.headers) != bool(other.headers): raise HeadersNeeded`（与原嵌套判断语义等价：headers 只能为 None 或非空 list） | 正确 ✓ |
| 3 | height 不等抛 InvalidDimensions | `if self.height != other.height: raise InvalidDimensions`（检查顺序与原实现一致：TypeError→HeadersNeeded→InvalidDimensions） | 正确 ✓ |
| 4 | 双无表头按列索引拼接 | `else:` 分支 `for index in range(self.width): _dset.append_col(col=self.get_col(index))` 处理 self 与 other；`_dset = Dataset()` 保持 headers=None，不对 None 表头迭代或相加 | 正确 ✓ |
| 5 | 有表头按表头拼接 | `if self.headers:` 分支遍历 self.headers / other.headers 取列，`_dset.headers = self.headers + other.headers` | 与原实现等价 ✓ |
| 6 | 不同宽度允许、保持左右各自列顺序 | 仅校验 height，不校验 width；self 列在前、other 列在后 | 正确 ✓ |
| 7 | 单元格类型不转换 | `get_col`/`self[column]` 取原值引用、`append_col` 逐值插入，不转换 | 正确 ✓ |
| 8 | 不就地修改输入 | 基于新 `Dataset` 构建，`self.headers + other.headers` 产生新 list，不别名输入 headers | 正确 ✓ |

## 边界处理核验

- 双方均 headerless 且 height 相等（含不同 width）：按列索引拼接，结果 headers=None。
- headerless 空表（width=0）：`range(0)` 不迭代，与其它空表拼接返回空 headerless Dataset；与非空表 height 不等则按规则抛 InvalidDimensions。
- headerful 分支结果 headers 为 `self.headers + other.headers`，长度=左 width+右 width，通过 `_set_headers` 校验。
- 混用有表头/无表头、height 不等：异常类型与触发顺序均正确（测试逐项双向断言）。

## 回归测试覆盖核验

`-k stack` 收集到 8 个用例（全部通过）：

1. `test_column_stacking`（既有，headerful 拼接）
2. `test_row_stacking`（既有，stack() 行拼接）
3. `test_stack_rejects_non_dataset`（TypeError）
4. `test_column_stacking_without_headers`（无表头拼接 + headers None + 字符串键访问 HeadersNeeded）
5. `test_column_stacking_different_widths_preserves_column_order`（不同宽度/列顺序，headerless 与 headerful 双分支）
6. `test_column_stacking_preserves_cell_types`（逐单元格类型一致，含 str/int/float/bool/None）
7. `test_column_stacking_does_not_modify_inputs`（输入 dict/width/height/title/headers 均不变）
8. `test_stack_cols_incompatible_inputs`（HeadersNeeded 与 InvalidDimensions 双向断言）

覆盖 REQ-1..REQ-13 / AC-1..AC-14 的场景；无遗漏、无跳过、无弱化断言。

## 文档/注释一致性核验（REQ-14..REQ-17）

docstring 四点说明与实现逐条一致：

| # | docstring 要点 | 实现对照 | 判定 |
| --- | --- | --- | --- |
| 1 | 双无表头按列索引拼接、结果仍无表头 | headerless 分支 | 准确 ✓ |
| 2 | 仅一方有表头抛 HeadersNeeded | bool 不相等判断 | 准确 ✓ |
| 3 | height 不等抛 InvalidDimensions | height 比较 | 准确 ✓ |
| 4 | 兼容示例可复制运行 | 本地已执行三片段，输出与注释一致（见下） | 准确 ✓ |

兼容示例本地执行结果：
- `a.stack_cols(b)` → `headers=None`，`c[0] == (1, 'x', 2.0, True, None)` ✓
- `d.stack_cols(b)` → 抛 `HeadersNeeded` ✓
- `a.stack_cols(e)` → 抛 `InvalidDimensions` ✓

另：docstring 所述 `other` 非 Dataset 抛 TypeError、宽度可不一致、self 列在前 other 列在后、单元格类型沿用、不修改输入，均与实现一致。

## 备注（非违规、不引入改动）

- docstring 中 “When both ``Dataset`` instances have headers, columns are joined by matching headers” 的 “matching headers” 措辞略宽：实现实为按各自表头取列后拼接（self 列在前、other 列在后），并不在 self 与 other 之间做表头匹配/对齐。该行为为既有 baseline 行为，本轮未改变，不影响四点要求，属可接受的措辞，不构成违规，故不修改。
- 既有行为限制（非本轮引入）：headerful 数据集中存在重复表头名时 `self[column]` 取首个匹配列，非本轮改动范围。

## 结论

未发现规则违规与需修复的真实缺陷；实现改动、边界处理、回归测试覆盖与文档/注释相互一致。无需修改任何代码/测试/文档。UT（8 passed, 156 deselected, exit 0）印证。
