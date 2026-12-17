本轮完成。

## 变更内容

仅更新 `src/tablib/core.py` 中 `Dataset.stack_cols` 的公开文档（docstring，经 `api.rst` 的 autodoc 暴露给用户），未新增功能。新说明覆盖：

- **行数需一致**：行数不同抛出 `InvalidDimensions`；
- **双有表头**：表头按序拼接、按列名连接，并给出示例（`['a','b','c']`、`(1, 2, 3)`）；
- **双无表头**：按数字列索引拼接（左列在前、右列在后），结果无表头，并给出两行示例；
- **有表头与无表头混用**：抛出 `HeadersNeeded`。

## Review

本地 review 通过（`git diff -- src/tablib/core.py` 见上），仅修改 docstring，逻辑代码与测试未变。

## UT 结果

命令：

```
PYTHONPATH="src:/tmp/tablib_test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

退出码：`0`

结果：`11 passed, 156 deselected in 0.31s`

未执行模拟编译、部署、功能测试、AB 或 CD。