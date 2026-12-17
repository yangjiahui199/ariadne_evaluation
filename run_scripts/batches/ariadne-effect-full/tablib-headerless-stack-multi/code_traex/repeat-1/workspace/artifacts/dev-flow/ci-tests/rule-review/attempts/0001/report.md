# rule_review 报告（attempt 0001）

## 范围核验

- 允许范围：`src/tablib/core.py`（仅 stack_cols）、`tests/test_tablib.py`（stack_cols 相关测试）、公开说明（docstring / docs）。
- 实际变更（review manifest 对基线 diff）：仅 `src/tablib/core.py` 与 `tests/test_tablib.py` 两个文件内容变化，无新增/删除文件。
- 未触碰依赖/构建配置（pyproject.toml、tox.ini、pytest.ini、.coveragerc、requirements 等），未改动 src/tablib 其他模块（formats、utils、exceptions 等）。

## 差异核对

- `src/tablib/core.py`：仅 `stack_cols` 方法体与 docstring。新增 `self.headers is None and other.headers is None` 分支，按 `range(self.width)` / `range(other.width)` 逐列 `get_col(index)` 拼接，不迭代 None；else 分支保持原 header 拼接行为；头部 HeadersNeeded 守卫与 height 校验保持原样。
- `tests/test_tablib.py`：新增 `test_headerless_stack_cols`、`test_stack_cols_rejects_mixed_headers`、`test_stack_cols_rejects_dimension_mismatch`。

## 结论

无禁止文件、无越权改动、无占位实现；差异真实且符合任务约束 C-1/C-2。status = passed。
