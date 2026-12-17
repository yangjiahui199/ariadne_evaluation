本轮完成。

## 变更内容

为 `Dataset.stack_cols` 补充了可被 `-k stack` 选中的自动化回归（`tests/test_tablib.py`，测试名均含 `stack`）：

- **双无表头** `test_stack_cols_without_headers_row_count_and_order`：两行三列 + 两行一列拼接后仍为两行（`height == 2`）、四列（`width == 4`），左列在前、右列在后；
- **输入不可变** `test_stack_cols_does_not_modify_inputs`：分别覆盖有表头和无表头两种情况，拼接前后 `headers` 与 `dict` 不变；
- **多列顺序** 由 `test_column_stacking_without_headers_preserves_order_and_types` 与 `test_column_stacking_headers` 覆盖（按列位置/按列名保持顺序）；
- **不兼容输入** 由 `test_column_stacking_mixed_headers_raises`（单侧表头 → `HeadersNeeded`）、`test_column_stacking_with_headers_height_mismatch` 与 `test_column_stacking_without_headers_height_mismatch`（行数不等 → `InvalidDimensions`）、`test_stack_rejects_non_dataset`（非 Dataset → `TypeError`）覆盖。

未跳过旧用例、未放松断言、未使用真实外部服务。

## Review

本地 review 通过（`git diff -- tests/test_tablib.py` 见上）。`--collect-only -k stack` 确认共收集 11 个测试，全部名称含 `stack`。

## UT 结果

命令：

```
PYTHONPATH="src:/tmp/tablib_test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

退出码：`0`

结果：`11 passed, 156 deselected in 0.21s`

未执行模拟编译、部署、功能测试、AB 或 CD。