本轮完成。

## 变更内容

**`src/tablib/core.py` — `stack_cols`**：本轮无需改动。上一轮的无表头修复已经满足本轮的验收要求——无表头分支用 `range(self.width)` / `range(other.width)` 依次 `get_col(index)`，天然做到：
- 各自列序保持（左表列在前、右表列在后，各自内部按数字列位置升序）；
- 单元格值原样写入新 `Row`，`append_col` 只做 `list()` 浅拷贝与 `row.insert`，不做任何类型转换；
- 全程只写入新建的 `_dset`，从不写 `self._data` 或 `other._data`，左右输入不被就地更改。

**`tests/test_tablib.py` — 新增 `test_column_stacking_no_headers_preserves_order_and_inputs`**（`test_tablib.py:538`）
- 左表 3 列（`str`/`int`/`date`）× 右表 2 列（`float`/`bool`），不同宽度；
- 断言拼接后仍无表头、宽 5 高 2、逐行值正确；
- 断言逐单元格类型保持 `[str, int, date, float, bool]`；
- 断言左右输入的 `[:]`、`width`、`headers` 均不变（快照对比）。

## 本地 review

`git diff` 已核对：core.py 与本轮要求一致（无表头按数字位置拼接、不改输入），本轮 diff 仅新增上述测试；新测试覆盖列序、数据类型、输入非就地修改三方面，与现有 `test_column_stacking`（有表头）和 `test_column_stacking_no_headers`（双无表头不同宽度）互补。

## UT 结果

- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（`$test_deps=/tmp/tmp.jche0rcL4L`，复用上轮隔离依赖，已确认存在）
- 退出码：`0`
- 结果：`5 passed, 156 deselected in 0.24s`

通过的 5 项：`test_row_stacking`、`test_column_stacking`、`test_column_stacking_no_headers`、`test_column_stacking_no_headers_preserves_order_and_inputs`、`test_stack_rejects_non_dataset`。未执行编译、部署、功能测试、AB 或 CD。