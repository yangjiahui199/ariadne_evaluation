本轮完成。

## 变更内容

本轮核心实现（上一轮的 `stack_cols` 无表头按列位置拼接逻辑）已满足「保持列顺序与数据类型、不就地更改输入」的要求，因此 `src/tablib/core.py` 无需再改动；本轮主要补充显式覆盖这些约束的相关测试。

**`tests/test_tablib.py`**

新增 `test_column_stacking_without_headers_preserves_order_and_types`：

- 左表宽 3（`int`/`str`/`float`），右表宽 2（`None`/`str` + `bool`/`str`），宽度不同；
- 断言结果 `headers is None`、`width == 5`，且行内容按「左列在前、右列在后」合并；
- 逐项断言单元格类型保持（`int`、`str`、`float`、`None`、`bool`）；
- 用 `left.dict`/`right.dict` 拼接前后对比，断言左右输入未被就地修改，且 `headers` 仍为 `None`。

## Review

本地 review 通过（`git diff` 见上）。实现上 `get_col(index)` 返回新列表、`append_col` 内部 `list(col)` 复制，且结果写入新建的 `_dset`，不会触碰 `self`/`other`；顺序由「先遍历左表列索引、再遍历右表列索引」保证，类型直接透传。

## UT 结果

命令：

```
PYTHONPATH="src:/tmp/tablib_test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

退出码：`0`

结果：`6 passed, 156 deselected in 0.23s`

未执行模拟编译、部署、功能测试、AB 或 CD。