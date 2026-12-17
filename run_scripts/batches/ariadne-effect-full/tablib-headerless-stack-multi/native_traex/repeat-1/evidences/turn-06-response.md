本轮完成。结果汇总如下。

## 本地 review

本轮**无需改动 `src/tablib/core.py`**（现有实现已正确）；变更仅为 `tests/test_tablib.py` 新增一条回归：

- `test_column_stacking_three_and_one_columns` —— 直接对应验收场景：两行三列 + 两行一列按列拼接，断言结果仍为 `height == 2`、`width == 4`，左右侧列顺序保持（左三列在前、右一列在后），且左右输入未被修改（`left.dict`/`right.dict` 不变、各自宽度保持 3 和 1、表头仍为 `None`）。

`-k stack` 实际收集到的 9 条用例覆盖了本轮要求的四类回归：

| 类别 | 用例 |
|---|---|
| 双无表头 | `test_column_stacking_without_headers`、`test_column_stacking_three_and_one_columns`、`test_column_stacking_different_widths_without_headers` |
| 多列顺序 | `test_column_stacking_three_and_one_columns`、`test_column_stacking_different_widths_without_headers`、`test_column_stacking_different_widths_with_headers` |
| 输入不可变 | 上述不同宽度用例中对 `left.dict`/`right.dict` 前后一致的断言 |
| 不兼容输入 | `test_stack_rejects_non_dataset`（TypeError）、`test_column_stacking_rejects_mixed_headers`（HeadersNeeded）、`test_column_stacking_rejects_height_mismatch`（InvalidDimensions） |

所有测试名均含 `stack`（`stacking`/`stack`），确保被 `-k stack` 选中；未跳过旧用例、未放松断言、未使用外部服务。

## UT 执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```
其中 `test_deps` 为本轮新建的隔离依赖目录（已安装 `pytest>=8,<10`、`xlrd`、`odfpy`、`openpyxl`）。

退出码：`0`

结果：
```
9 passed, 156 deselected in 0.25s
```

收集清单确认（9/165 collected）：
```
test_row_stacking
test_column_stacking
test_column_stacking_without_headers
test_column_stacking_three_and_one_columns
test_column_stacking_different_widths_without_headers
test_column_stacking_different_widths_with_headers
test_column_stacking_rejects_mixed_headers
test_column_stacking_rejects_height_mismatch
test_stack_rejects_non_dataset
```

本轮未执行模拟编译、部署、功能测试、AB 或 CD。