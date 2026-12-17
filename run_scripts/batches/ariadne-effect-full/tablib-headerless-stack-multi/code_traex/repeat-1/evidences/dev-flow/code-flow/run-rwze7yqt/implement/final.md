完成。

本轮 dev_flow/implement 已完成并核验通过：

- 上游前置：`prepare` succeeded（`cli.snapshot_supported=true`）、`requirement-plans` succeeded（plan 含新增 REQ-4，`ab_required=false`、`cd_required=false`），`result.json` 原为 `running`。
- 本轮任务 REQ-4：四类 `stack_cols` 回归齐全，用例名均含 `stack`，可被 `-k stack` 选中：
  - 双无表头：`test_headerless_stack_cols`
  - 多列顺序：`test_stack_cols_different_widths_*`、`test_stack_cols_2x3_with_2x1_keeps_rows_and_order`
  - 输入不可变：本轮新增 `test_stack_cols_does_not_mutate_inputs`
  - 不兼容输入：`test_stack_cols_rejects_mixed_headers`、`test_stack_cols_rejects_dimension_mismatch`、`test_stack_rejects_non_dataset`
- 未跳过旧用例、未放松断言、未调用真实外部服务。

验证结果：
- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 退出码：`0`
- 结果：`10 passed, 156 deselected in 0.27s`
- 本地 review 通过：仅 `src/tablib/core.py` 与 `tests/test_tablib.py` 变更，未触碰禁止路径。

产物已落盘：`implementation.json`、`source.json`（重算 source/test/review 快照）、`gate.json`、`changes.diff`、`changes.jsonl`、日志，以及固定最小结果 `artifacts/dev-flow/implementations/result.json` = `{"conclusion": "succeeded"}`。