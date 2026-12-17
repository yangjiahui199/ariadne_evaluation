本轮完成。

## 变更内容

**`src/tablib/core.py` — `stack_cols`**（`core.py:769`）
- 修复了双无表头数据集拼接时 `for column in self.headers` 遍历 `None` 导致的 `TypeError`。
- 有表头时保持原逻辑（拼接 `headers`，按列名取列）。
- 无表头时改为按数字列位置 `get_col(index)` 拼接，结果 `new_headers = None`（仍无表头）。
- 顺带修正了文档串里的拼写 `than` → `then`，并补充了无表头行为的说明。

**`tests/test_tablib.py` — 新增 `test_column_stacking_no_headers`**（`test_tablib.py:519`）
- 验证两个无表头、同行数的 Dataset 拼接后仍无表头、按列位置拼接正确（宽/高与逐行值）。

## 本地 review

`git diff` 已核对：逻辑分支清晰，表头/无表头两条路径分离；`new_headers` 在两条路径中均被赋值；`_dset.headers = None` 走现有 setter，等价于保持无表头。无副作用改动，依赖与不相关行为未动。

## UT 结果

- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（`$test_deps=/tmp/tmp.jche0rcL4L`）
- 退出码：`0`
- 结果：`4 passed, 156 deselected in 0.33s`

通过的 4 项：`test_row_stacking`、`test_column_stacking`、`test_column_stacking_no_headers`、`test_stack_rejects_non_dataset`。未执行编译、部署、功能测试、AB 或 CD。