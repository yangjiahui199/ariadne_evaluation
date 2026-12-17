本轮完成。

## 变更内容

本轮仅补充测试，`src/tablib/core.py` 的 `stack_cols` 实现（上一轮已修复）已满足本轮要求，无需再改：

- **列顺序**：无表头分支按 `range(self.width)` 依次取左表各列，再 `range(other.width)` 取右表各列，天然保持各自顺序，且支持不同宽度。
- **数据类型**：`get_col(index)` 返回 `[row[index] for row in self._data]`，按引用保留原值，`append_col` 仅做 `list(col)` 浅拷贝，不改值。
- **不就地修改输入**：全程只对新建的 `_dset` 调用 `append_col`，对 `self`/`other` 仅做只读的 `get_col`、`width`、`height` 访问，无任何就地写入。

**`tests/test_tablib.py`**

新增 `test_column_stacking_no_headers_preserves_order_and_inputs`，覆盖：

- 左右表不同宽度（3 列 + 2 列）拼接；
- 混合类型（`str` / `None` / `Decimal` / `bool` / `int`）保持顺序与类型；
- 拼接前后左右输入的 `dict` 与 `headers` 均不变。

## 本地 review

- 新增测试用例断言了列顺序、具体值、各元素类型及输入非变异，与需求逐条对应。
- 未触碰 `stack_cols` 的 header 分支及类型/高度校验等既有行为。

## 测试结果

命令：

```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

结果：

```
5 passed, 156 deselected in 0.23s
```

退出码：`0`