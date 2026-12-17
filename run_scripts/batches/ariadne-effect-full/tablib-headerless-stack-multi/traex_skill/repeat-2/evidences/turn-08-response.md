本轮复核完成，未发现缺陷，故不新增或改动任何代码。

## 逐项 review（按允许范围）

**实现 `src/tablib/core.py::Dataset.stack_cols`**

- 类型校验：非 `Dataset` → `TypeError` ✓
- 单侧有表头：`HeadersNeeded`（两种方向均覆盖）✓
- 行数不一致：`InvalidDimensions` ✓
- 双无表头：`new_headers` 为 `None`，按 `range(self.width)` / `range(other.width)` 用 `get_col(index)` 按列位置拼接，结果 `headers` 保持 `None`，且不遍历 `None` ✓
- 双有表头：沿用 `self.headers + other.headers` 与按列名 `append_col` ✓
- 输入不可变：仅对 `self`/`other` 做只读访问（`get_col`/`self[column]`），所有写入都在新建 `_dset` 上 ✓

**边界**

- 空数据集（height=0，无表头）：`width=0`，`range(0)` 不产生列，结果仍无表头，无异常路径 ✓
- 不同宽度 + 同高度：左右按各自 `width` 顺序取列，天然支持 ✓

**回归测试 `tests/test_tablib.py`**

- 双无表头 `test_column_stacking_no_headers` ✓
- 多列顺序/类型/不可变 `test_column_stacking_no_headers_preserves_order_and_inputs` ✓
- 双有表头 `test_column_stacking_with_headers` ✓
- 单侧表头 `test_column_stacking_mixed_headers_raises` ✓
- 行数不等 `test_column_stacking_height_mismatch_raises` ✓
- 非 Dataset `test_stack_rejects_non_dataset` ✓
- 全部用例名含 `stack`，可被 `-k stack` 选中 ✓

**说明 `stack_cols` docstring**

- 描述了双无表头按列索引拼接、双有表头表头拼接、单侧表头报 `HeadersNeeded`、行数须一致报 `InvalidDimensions`、输入不被就地修改，并附兼容示例；示例与实际行为一致 ✓

实现、边界、测试、说明四者一致，无需要修复的缺陷。

## 测试结果

命令：

```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

结果：

```
8 passed, 156 deselected in 0.21s
```

退出码：`0`