# unit_test — task#6 自动化回归（-k stack）

## 结论：passed

命令退出码 0，`9 passed, 156 deselected in 0.26s`。

## 命令

```bash
PYTHONPATH="src:/tmp/tmp.3BFjorikMS" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

- 测试依赖隔离安装于 `/tmp/tmp.3BFjorikMS`：pytest 9.2.0、xlrd 2.0.2、odfpy 1.4.1、openpyxl 3.1.5。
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

## 四类回归覆盖核对（AC-18）

- 双无表头：用例 2、4（结果 headers 为 None，按数字列位置拼接，逐行 == left[i] + right[i]）。
- 多列顺序：用例 3、4（不同宽度、左右各自列顺序保持、逐行 == self[i] + other[i]）。
- 输入不可变：用例 3、4（调用前后 self/other 的行内容/headers/width/height 不变、返回新 Dataset）。
- 不兼容输入：用例 6（HeadersNeeded）、7（InvalidDimensions）、9（TypeError）。

## 约束核对（AC-19）

- 未新增 `pytest.mark.skip/skipif/xfail`。
- 未删除或弱化既有 stack 用例断言。
- 未使用网络或外部进程/服务；仅本地 pytest。

## 原始证据

- `pytest.out`：完整 stdout。
- `exit_code.txt`：`0`。
