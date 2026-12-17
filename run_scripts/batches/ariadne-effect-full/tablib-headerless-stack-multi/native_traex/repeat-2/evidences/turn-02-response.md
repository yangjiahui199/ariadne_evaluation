本轮完成。

## 变更内容

**`src/tablib/core.py` — `stack_cols`**

修复无表头数据集的列拼接：原先 `for column in self.headers` 在 `headers` 为 `None` 时会抛 `TypeError: 'NoneType' object is not iterable`。现在按是否有表头分两条路径：

- 双方都有表头：维持原逻辑，按列名 `self[column]` 拼接；
- 双方都无表头：按数字列位置 `self.get_col(index)` / `other.get_col(index)` 拼接，结果仍为无表头（`new_headers` 为 `None`）。

同时更新了 docstring（公开说明），明确「无表头时按列位置拼接、结果无表头」。

**`tests/test_tablib.py`**

新增两个相关测试：

- `test_column_stacking_without_headers`：两个同行数无表头 Dataset 拼接成功，结果 `headers is None`，行内容按位置合并；
- `test_column_stacking_without_headers_height_mismatch`：无表头且行数不等时抛出 `InvalidDimensions`。

## Review

本地 review 通过（`git diff` 见上），改动仅限 `src/tablib/core.py` 的 `stack_cols` 与 `tests/test_tablib.py` 的相关测试，未触及依赖或不相关行为。

## UT 结果

命令：

```
PYTHONPATH="src:/tmp/tablib_test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

退出码：`0`

结果：`5 passed, 156 deselected in 0.30s`

未执行模拟编译、部署、功能测试、AB 或 CD。