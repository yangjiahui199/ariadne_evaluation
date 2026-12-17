# implement 本地 review + UT 证据（本轮 task：新增 stack_cols 四类回归测试）

- 时间：2026-12-06（本轮）
- 节点：dev_flow_ablation/implement（本地诊断口径，非 ci_test 门禁）

## 本地 review

- 差异范围：仅 `src/tablib/core.py`（stack_cols 方法体 + docstring）与 `tests/test_tablib.py`（stack_cols 相关用例）。
- 四类回归场景均已覆盖：
  1. 双无表头按数字列位置拼接、结果仍无表头且不遍历 None → `test_column_stacking_without_headers`（断言 `stacked.headers is None`，实现分支用 `range(width)` + `get_col(index)`，不迭代 None）。
  2. 不同宽度左右表按列拼接后左右各自列顺序与单元格数据类型保持不变 → `test_column_stacking_without_headers`（左宽 2 / 右宽 3）与 `test_column_stacking_without_headers_preserves_cell_types`（str/int/float/bool/None/datetime/Decimal 逐单元格断言值与 `type`）。
  3. 拼接不就地修改左右输入对象与数据 → `test_column_stacking_without_headers_does_not_modify_inputs`（前后快照不变 + Row 非同一对象 + 修改结果不泄漏到输入）。
  4. 不兼容输入保持既有异常行为 → `test_column_stacking_one_sided_headers_raises`（单侧表头 HeadersNeeded，双向）与 `test_column_stacking_height_mismatch_raises`（行数不匹配 InvalidDimensions，无表头与有表头）。
- 新增测试函数名均含子串 `stack`（`test_column_stacking_*`、`test_stack_*`），可被 `pytest -k stack` 选中。
- 未引入 `pytest.skip` / `pytest.mark.xfail` 等跳过或弱化断言手段；未删除旧用例、未放宽既有断言；仅使用本地内存 Dataset 数据，无真实外部服务。

## 单元测试

- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（test_deps=/tmp/tmp.Ow4MvQZFrK）
- 退出码：0
- 结果：`9 passed, 156 deselected`
