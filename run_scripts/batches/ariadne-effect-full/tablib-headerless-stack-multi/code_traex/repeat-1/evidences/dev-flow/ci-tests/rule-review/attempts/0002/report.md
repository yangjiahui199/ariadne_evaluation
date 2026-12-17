# rule_review 报告（attempt 0002）

## 范围核验

- 允许范围（计划约束 C-1/C-2）：`src/tablib/core.py`（仅 `stack_cols`）、`tests/test_tablib.py`（`stack_cols` 相关测试）、公开说明（docstring / docs）。
- 实际变更（review manifest 对基线 `944f14b4…` 的 diff）：无新增、无删除文件；仅 `src/tablib/core.py` 与 `tests/test_tablib.py` 两个文件内容变化，共 77 项 manifest 条目数量不变。
- 未触碰依赖/构建配置（pyproject.toml、tox.ini、pytest.ini、.coveragerc、requirements 等），未改动 src/tablib 其他模块（formats、utils、exceptions 等）。

## 差异核对

- `src/tablib/core.py`：仅 `stack_cols` 的 docstring 与方法体。新增 `self.headers is None and other.headers is None` 分支：分别按 `range(self.width)` / `range(other.width)` 逐列 `get_col(index)` 拼接，各自独立遍历，天然支持左右表不同宽度，结果保持无表头；else 分支保持原有按 header 拼接逻辑。`HeadersNeeded` 守卫与 height 校验保持原样，无越权改动。
- `tests/test_tablib.py`：新增 `test_headerless_stack_cols`、`test_stack_cols_rejects_mixed_headers`、`test_stack_cols_rejects_dimension_mismatch`、`test_stack_cols_different_widths_headerless_preserve_order_and_types`、`test_stack_cols_different_widths_with_headers_preserve_order_and_types`，均为 `stack_cols` 相关测试。

## REQ-2 专项核对（不同宽度、保持列顺序与类型、不就地修改输入）

- 列顺序：无表头分支按左表 `range(self.width)` 后右表 `range(other.width)` 顺序逐列追加；有表头分支按 `self.headers` 后 `other.headers` 顺序逐列追加，均严格先左后右。
- 数据类型：`get_col(index)` / `self[column]` 直接返回单元格原始值，`append_col` → `rpush_col` 仅写入新建 `_dset`，无字符串化或类型强转。
- 不就地修改：拼接目标为新建 `Dataset()`，`get_col` 用列表推导生成新列表，不写入 `self`/`other`；未调用任何会修改输入的 setter。

## 结论

无禁止文件、无越权改动、无占位实现；差异真实且符合任务约束 C-1/C-2。status = passed。
