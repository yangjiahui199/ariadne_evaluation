本轮完成。

## 回归覆盖核对

本轮要求的四类回归已全部存在，且测试名均含 `stack`，被 `-k stack` 实际选中并运行：

| 要求 | 覆盖测试 |
| --- | --- |
| 双无表头 | `test_column_stacking_no_headers`（`test_tablib.py:519`） |
| 多列顺序 | `test_column_stacking_no_headers_preserves_order_and_inputs`（`:538`） |
| 输入不可变 | `test_column_stacking_no_headers_preserves_order_and_inputs`（`:538`，快照对比 `[:]`/`width`/`headers`） |
| 不兼容输入 | `test_stack_rejects_non_dataset`（`TypeError`，`:624`）、`test_column_stacking_headers_only_one_side_raises`（`HeadersNeeded`，`:597`）、`test_column_stacking_height_mismatch_raises`（`InvalidDimensions`，`:611`） |

另有既有的 `test_row_stacking`、`test_column_stacking`、`test_column_stacking_concatenates_headers` 一并被 `-k stack` 选中。本轮未新增代码：这些回归已在前几轮落地，未跳过旧用例、未放松断言、未使用真实外部服务。

## 本地 review

`git status` 仅两文件改动（`src/tablib/core.py`、`tests/test_tablib.py`，`+122/-9`），`tests` 新增的 105 行全部是 `stack` 相关回归；core.py 仍只含 `stack_cols` 的无表头修复。未引入依赖或无关行为变化。

## UT 结果

- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（`$test_deps=/tmp/tmp.jche0rcL4L`）
- 退出码：`0`
- 结果：`8 passed, 156 deselected in 0.25s`

通过的 8 项：`test_row_stacking`、`test_column_stacking`、`test_column_stacking_no_headers`、`test_column_stacking_no_headers_preserves_order_and_inputs`、`test_column_stacking_concatenates_headers`、`test_column_stacking_headers_only_one_side_raises`、`test_column_stacking_height_mismatch_raises`、`test_stack_rejects_non_dataset`。未执行编译、部署、功能测试、AB 或 CD。