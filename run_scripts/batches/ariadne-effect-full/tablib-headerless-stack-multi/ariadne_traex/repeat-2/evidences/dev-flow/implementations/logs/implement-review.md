# implement 核实记录

- checked_at: 2026-11-28T13:32:07Z
- plan_ref: artifacts/dev-flow/requirement-plans/plan.json
- implementation_action: reused（工作区已本地验收的候选，仅核实与证据登记，未做源码/测试/文档改动，未新增功能）

## 1) Dataset.stack_cols 实现核实（src/tablib/core.py:769-848）

- 双无表头：`self.headers is None` 时按 `range(self.width)`/`range(other.width)` 调 `get_col(index)` 按数字列索引拼接；`new_headers` 由 `None + None` 抛 TypeError 归一为 None，结果 headers=None；不遍历 None/空表头（Dataset.headers setter 在 core.py:316-322 将空集合归一为 None）。
- 双有表头：else 分支按 `self.headers`/`other.headers` 逐列表头名 `self[column]`/`other[column]` 取值拼接，`new_headers = self.headers + other.headers` 连接表头。
- 仅一侧有表头：`if self.headers or other.headers: if not self.headers or not other.headers: raise HeadersNeeded`（双向覆盖）。
- 行数不一致：`if self.height != other.height: raise InvalidDimensions`。
- other 非 Dataset：`if not isinstance(other, Dataset): raise TypeError(...)`。
- 不同宽度/顺序/类型/不可变：无宽度限制逐列 `append_col`；`get_col`(core.py:617-620) 与 `self[column]`(core.py:177-185) 返回新列表保留类型；写操作仅作用于新建 `_dset`，不就地修改输入。

结论：REQ-F1..F4 与 ACC-F1..F4 均满足。

## 2) 回归测试核实（tests/test_tablib.py）

- 名含 stack 用例共 13 个（test_row_stacking、test_column_stacking 及 10 个新增 test_column_stacking_* / test_stack_cols_*、既有 test_stack_rejects_non_dataset）。
- 覆盖双无表头（test_column_stacking_headerless、test_stack_cols_headerless_by_index）、多列顺序/类型保持（test_column_stacking_different_widths、test_stack_cols_preserves_order_and_types、test_column_stacking_headerless_different_widths）、输入不可变（test_column_stacking_different_widths、test_column_stacking_headerless_different_widths、test_stack_cols_does_not_mutate_inputs）、不兼容输入（test_column_stacking_single_headers_raises、test_column_stacking_height_mismatch_raises、test_stack_cols_incompatible_inputs_raise、test_stack_rejects_non_dataset）。
- git diff 显示 tests/test_tablib.py 仅新增 244 行，无删除/放宽断言，无 skip/删除旧用例，未使用真实外部服务。

结论：REQ-F6 与 ACC-T1 满足。

## 3) docstring 核实（src/tablib/core.py:769-812）

- 已说明双无表头按列索引、双有表头按表头名、单侧表头抛 HeadersNeeded、行数不一致抛 InvalidDimensions、other 非 Dataset 抛 TypeError。
- 含双有表头与双无表头两个示例及 :raises: 说明。
- git diff 确认仅改 docstring 文本（实现分支变更属 TODO-IMPL-1 行为），未改实现逻辑、未新增其他功能。

结论：REQ-F5 与 ACC-F5 满足。

## 验证命令与结果

- 隔离依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`，退出码 0。
- UT：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → 退出码 0，`13 passed, 156 deselected`。
- 快照：dev_sim snapshot（source/test/review）退出码 0，见 source.json。

本轮仅做核实与证据登记；未执行 CI/AB/CD。
