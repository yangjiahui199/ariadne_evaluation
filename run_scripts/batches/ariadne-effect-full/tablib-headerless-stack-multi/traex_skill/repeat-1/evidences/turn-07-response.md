本轮完成。

## 变更内容

**`src/tablib/core.py` — `stack_cols` 文档串**（`core.py:769`）
补充了用户可见说明，覆盖三处要求：
- 双有表头：按表头名拼接，结果表头为左表头 + 右表头；
- 双无表头：按数字列位置拼接，结果仍无表头；
- 边界：行数不一致报 `InvalidDimensions`，仅一侧有表头报 `HeadersNeeded`，并说明左右输入不被修改。

同时附上兼容例子（左 2 行 2 列 + 右 2 行 1 列 → 2 行 3 列），已用 `python3 -c` 实测例子输出为 `[('John', 90, 3.5), ('George', 67, 2.5)]`、`headers=None`，与文档注释一致。本轮仅更新说明，未新增功能。

## 本地 review

`git diff` 显示本轮仅改 `stack_cols` 的 docstring；功能实现与上轮一致（`try/except TypeError` → 显式 `if self.headers:` 分支 + 无表头按 `get_col(index)` 拼接）。文档措辞与实际行为逐条核对一致。

## UT 结果

- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（`$test_deps=/tmp/tmp.jche0rcL4L`）
- 退出码：`0`
- 结果：`8 passed, 156 deselected in 0.27s`

未执行编译、部署、功能测试、AB 或 CD。