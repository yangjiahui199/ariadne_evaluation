本轮完成。

## 变更内容

仅更新 `src/tablib/core.py` 中 `stack_cols` 的文档字符串，未改任何功能逻辑。新 docstring 说明：

- **双无表头**：按列位置（数字索引）拼接，结果仍无表头，并给出例子（3 列 + 1 列 → 4 列）。
- **双有表头**：按表头拼接，结果表头为两表头列表的拼接，并给出例子。
- **单侧有表头混用**：不支持，抛 `HeadersNeeded`。
- **边界**：两输入行数必须一致，否则抛 `InvalidDimensions`；并说明左右输入均不被就地修改。

## 本地 review

- 仅改动 docstring，未触碰 `stack_cols` 实现与任何测试逻辑。
- 文档中的行为描述与当前实现（`HeadersNeeded` / `InvalidDimensions` / 无表头按 `get_col(index)` 拼接）逐一吻合。

## 测试结果

命令：

```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

结果：

```
8 passed, 156 deselected in 0.27s
```

退出码：`0`