# unit_test — 多列保持顺序且不改变输入

## 结论：passed

- 命令：`PYTHONPATH="src:/tmp/tmp.Uj1JlKj8ld" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 退出码：0
- 结果：`6 passed, 156 deselected in 0.22s`

## 隔离依赖

`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`

安装于 `/tmp/tmp.Uj1JlKj8ld`（pytest 9.2.0 / xlrd 2.0.2 / odfpy 1.4.1 / openpyxl 3.1.5）。原测试文件在收集时导入格式插件，隔离依赖确保可收集。

## 通过用例（-k stack）

- `test_row_stacking`
- `test_column_stacking`
- `test_column_stacking_without_headers`
- `test_column_stacking_preserves_order_types_and_inputs`
- `test_column_stacking_without_headers_preserves_order_types`
- `test_stack_rejects_non_dataset`

## 覆盖率口径

本轮 `-o addopts=` 关闭 pytest.ini 的 `--cov`；task 未规定覆盖率阈值，只报告真实结果，不编造覆盖率数值。
