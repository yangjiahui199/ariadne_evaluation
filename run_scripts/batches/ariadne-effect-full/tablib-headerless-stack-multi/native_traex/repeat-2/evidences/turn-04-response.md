本轮完成。

## 变更内容

`src/tablib/core.py` 中 `stack_cols` 无需进一步改动：上一轮实现已保留原有「双有表头按列名拼接、单侧有表头报 `HeadersNeeded`、行数不匹配报 `InvalidDimensions`」的行为（异常检查顺序与原版一致）。本轮补充覆盖这些既有约束的相关测试。

**`tests/test_tablib.py`** 新增 3 个测试：

- `test_column_stacking_headers`：双有表头且表头不同（左 `('first','last')`、右 `('gpa',)`），断言表头按序拼接为 `['first','last','gpa']`，行内容按列名正确合并；
- `test_column_stacking_mixed_headers_raises`：只有一侧有表头时，两个方向（`headed.stack_cols(headerless)` 与反向）均抛 `HeadersNeeded`；
- `test_column_stacking_with_headers_height_mismatch`：双有表头但行数不等时抛 `InvalidDimensions`。

## Review

本地 review 通过（`git diff` 见上）。`stack_cols` 现有逻辑：

- 双有表头：`new_headers = self.headers + other.headers`，列按 `self[column]`/`other[column]` 拼接，行为与基线一致；
- 单侧有表头：`if self.headers or other.headers:` → `HeadersNeeded`；
- 行数不等：`if self.height != other.height:` → `InvalidDimensions`。

## UT 结果

命令：

```
PYTHONPATH="src:/tmp/tablib_test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

退出码：`0`

结果：`9 passed, 156 deselected in 0.25s`

未执行模拟编译、部署、功能测试、AB 或 CD。