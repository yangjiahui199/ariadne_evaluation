# rule_review 报告（attempt 0004）

- 阶段：rule_review
- 结论：**passed**（未发现规则违规）
- 审查对象：本次文档改动（impl-0003 / TODO-8）——`src/tablib/core.py` 中 `Dataset.stack_cols` 的 docstring 更新，及其相对上一轮 CI（unit-test attempt 0004，source 单文件 sha256 `cbcb59dd…`）的增量。

## 范围核验（变更是否仅限用户可见说明）

| 检查项 | 结果 |
| --- | --- |
| 本次增量是否改动 `stack_cols` 实现逻辑 | 否。changes.jsonl `impl-0003` 记录 changed_files 仅 `src/tablib/core.py`，摘要为“仅更新 stack_cols docstring…未改实现逻辑与测试”；当前 `stack_cols` 方法体与上一轮已通过 CI 的版本一致（TypeError/HeadersNeeded/InvalidDimensions 检查、有表头拼接分支、无表头按列索引分支均未变）。 |
| 是否改动 `tests/test_tablib.py` | 否。`sha256(tests/test_tablib.py)` = `811d14c4…`，与上一轮 UT（attempt 0004）完全一致。 |
| 是否改动 `HISTORY.md` / `docs/**` / 其它公开文档 | 否。TODO-9 为 not_required，docstring 已完整承载说明，未触碰其它文件。 |

说明：`git diff`（工作区相对 git HEAD 基线）同时包含更早实现阶段（impl-0001/0002）引入的 `stack_cols` 无表头拼接实现与对应测试，这些已在上轮 CI 验证通过，属于本次文档任务的既有基线，不属于本次文档改动。

## 描述准确性核验（任务要求的四点）

| # | 要求 | docstring 原文要点 | 实现对照 | 判定 |
| --- | --- | --- | --- | --- |
| 1 | 双无表头输入按列索引拼接 | “When both are headerless, columns are joined by column index (position) and the returned ``Dataset`` remains headerless.” | `else:` 分支 `for index in range(self.width): _dset.append_col(col=self.get_col(index))`，随后处理 other；`_dset = Dataset()` 保持 `headers=None` | 准确 ✓ |
| 2 | 有表头与无表头混用仍报错 | “When exactly one of the two has headers set, ``HeadersNeeded`` is raised.” | `if bool(self.headers) != bool(other.headers): raise HeadersNeeded` | 准确 ✓ |
| 3 | 输入行数需一致 | “The two datasets must have the same height (number of rows), or ``InvalidDimensions`` is raised.” | `if self.height != other.height: raise InvalidDimensions` | 准确 ✓ |
| 4 | 包含兼容示例 | `Example::` 代码块含三片段 | 三片段分别演示双无表头拼接、混用抛 HeadersNeeded、行数不等抛 InvalidDimensions | 准确 ✓ |

另有 docstring 所述 `other` 非 `Dataset` 抛 `TypeError`（`if not isinstance(other, Dataset): raise TypeError`）、宽度可不一致（仅校验 height）、self 列在前 other 列在后保持各自顺序、单元格类型沿用原值、不修改输入表，均与实现一致。

## 兼容示例可运行性核验

已在本地执行 docstring 中的示例代码（`PYTHONPATH=src`），结果与文档一致：

- `a.stack_cols(b)`：`headers is None` 为 True，`c[0] == (1, 'x', 2.0, True, None)`；
- `d.stack_cols(b)`：抛 `HeadersNeeded`；
- `a.stack_cols(e)`：抛 `InvalidDimensions`。

## 备注（非违规）

- docstring 中 “When both ``Dataset`` instances have headers, columns are joined by matching headers” 的 “matching headers” 措辞略宽：实现实际为按各自表头取列后拼接（self 列在前、other 列在后），并不在 self 与 other 之间做表头匹配/对齐。该行为为 baseline 既有行为，本次未改变，不影响四点要求，属可接受的措辞，不构成违规。

## 结论

文档改动仅限 `Dataset.stack_cols` 的用户可见 docstring，未改实现逻辑、未改测试、未改其它文档；四点说明（双无表头按列索引拼接、混用抛 HeadersNeeded、行数需一致抛 InvalidDimensions、兼容示例）描述准确，示例可复制运行且与实现一致。UT（8 passed, exit 0）与之印证。
