# rule_review 0005

- 时间：2026-11-28T13:56:13Z
- 基线 review snapshot：`944f14b435fd2af37dbc81978fdf27f99a6c5b1cc3d88e2d3734875d8b5fd8e3`
- 当前 review snapshot：`0184c96174f2a44926f5554e823dcf2739dc6f54b21f7a1ba6db1309304c69c3`

## 差异核验

逐路径 sha256 对比（`dev_sim snapshot . --manifest`，按 scope.json 排除产物/生成物/缓存）：

| 项 | 结果 |
| --- | --- |
| 内容变化文件 | `src/tablib/core.py`、`tests/test_tablib.py` |
| 新增文件 | 无 |
| 删除文件 | 无 |
| entry_count | 77 → 77 |

## 变更内容核验（git diff）

- `src/tablib/core.py`：仅 `stack_cols` 方法与 docstring 变化。headerless 分支不再迭代 `None`（改用 `range(self.width)` / `range(other.width)` 按数字列位置 `get_col(index)` 拼接），结果 `Dataset` 保持无表头；有表头分支沿用 `self.headers + other.headers`，混合表头与行数校验保留。在允许范围（C-1：core.py 仅 stack_cols）。
- `tests/test_tablib.py`：仅 stack 相关用例变化，四类回归齐全且用例名均含 stack：
  - 双无表头：`test_headerless_stack_cols`
  - 多列顺序：`test_stack_cols_different_widths_headerless_preserve_order_and_types`、`test_stack_cols_2x3_with_2x1_keeps_rows_and_order`、`test_stack_cols_different_widths_with_headers_preserve_order_and_types`
  - 输入不可变：`test_stack_cols_does_not_mutate_inputs`
  - 不兼容输入：`test_stack_cols_rejects_mixed_headers`、`test_stack_cols_rejects_dimension_mismatch`、`test_stack_rejects_non_dataset`
  - 无 skip/xfail，未放松既有断言，未调用真实外部服务。

## 结论

无禁止文件或越权改动，规则 review 通过。
