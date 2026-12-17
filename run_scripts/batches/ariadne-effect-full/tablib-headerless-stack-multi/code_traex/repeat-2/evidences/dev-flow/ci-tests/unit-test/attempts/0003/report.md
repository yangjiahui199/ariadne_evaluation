# unit_test — 有表头及非法混合的行为保持

## 结论：passed

- 命令：`PYTHONPATH="src:/tmp/tmp.3BFjorikMS" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 退出码：0
- 结果：`9 passed, 156 deselected in 0.23s`

## 隔离依赖

`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`

安装于 `/tmp/tmp.3BFjorikMS`（pytest 9.2.0 / xlrd 2.0.2 / odfpy 1.4.1 / openpyxl 3.1.5）。原测试文件在收集时导入格式插件，隔离依赖确保可收集；`PYTHONPATH="src:..."` 从本工作区 `src/tablib` 载入候选。

## 通过用例（-k stack，共 9 个）

- `test_row_stacking`
- `test_column_stacking`
- `test_column_stacking_without_headers`
- `test_column_stacking_preserves_order_types_and_inputs`
- `test_column_stacking_without_headers_preserves_order_types`
- `test_column_stacking_with_headers_keeps_header_concat`
- `test_column_stacking_mixed_headers_raises_headers_needed`
- `test_column_stacking_height_mismatch_raises_invalid_dimensions`
- `test_stack_rejects_non_dataset`

## 覆盖率口径

本轮 `-o addopts=` 关闭 pytest.ini 的 `--cov`；task 未规定覆盖率阈值，只报告真实结果，不编造覆盖率数值。

## 原始证据

- `pytest.out`：pytest 原始输出（`.........` 9 个通过点 + `9 passed, 156 deselected in 0.23s`）。
- `exit_code.txt`：`0`。
