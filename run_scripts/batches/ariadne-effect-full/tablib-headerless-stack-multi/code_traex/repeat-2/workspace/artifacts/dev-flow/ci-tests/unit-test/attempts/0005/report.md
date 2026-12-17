# unit_test — task#7 更新用户可见说明（-k stack）

## 结论：passed

命令退出码 0，`9 passed, 156 deselected in 0.23s`。

## 命令

```bash
PYTHONPATH="src:/tmp/ci-test-deps.0OcFre" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

- 测试依赖隔离安装于 `/tmp/ci-test-deps.0OcFre`：pytest 9.2.0、xlrd 2.0.2、odfpy 1.4.1、openpyxl 3.1.5。
- `-o addopts=` 关闭 pytest.ini 的 `--cov` 等附加参数，只跑 `-k stack` 命中的用例。
- Python 3.11.2，`src` 为工作区候选源码。

## 被选中的 9 个 stack 用例（函数名均含 `stack`）

1. `test_column_stacking`（双有表头，既有用例）
2. `test_column_stacking_without_headers`（双无表头）
3. `test_column_stacking_preserves_order_types_and_inputs`（有表头、不同宽度、顺序/类型/输入不变）
4. `test_column_stacking_without_headers_preserves_order_types`（无表头、不同宽度、顺序/类型/输入不变）
5. `test_column_stacking_with_headers_keeps_header_concat`（双有表头沿用表头拼接）
6. `test_column_stacking_mixed_headers_raises_headers_needed`（一侧有表头抛 HeadersNeeded，双向）
7. `test_column_stacking_height_mismatch_raises_invalid_dimensions`（行数不匹配抛 InvalidDimensions，有/无表头两分支）
8. `test_row_stacking`（行拼接，既有用例）
9. `test_stack_rejects_non_dataset`（非 Dataset 抛 TypeError）

## 与 task#7 说明更新的关系

本轮（task#7）为 docs-only 更新：在 `Dataset.stack_cols` docstring 补充兼容例子并完善边界说明，在 `HISTORY.md` 增加 `Dataset.stack_cols()` 新行为条目与兼容例子，未改动 stack_cols 实现逻辑、其他方法/属性、测试逻辑与依赖/构建/CI 配置。执行同一 `-k stack` UT（9 个用例全部通过、退出码 0）确认仅更新说明、REQ-1..REQ-3 行为不变，满足 AC-25。

## 原始证据

- `pytest.out`：命令与完整 stdout。
- `exit_code.txt`：`0`。
