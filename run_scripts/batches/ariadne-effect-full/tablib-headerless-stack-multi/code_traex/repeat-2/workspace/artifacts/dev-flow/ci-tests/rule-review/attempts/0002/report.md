# rule_review — 多列保持顺序且不改变输入

## 结论：passed

真实 `git diff` 仅涉及两个允许文件，无禁止目录/文件改动，无规则违规。

## 变更范围核对

- `src/tablib/core.py`：仅 `Dataset.stack_cols` 方法体及其 docstring 变更。
  - docstring：说明结果列保持 ``self`` 列在前、``other`` 列在后（各自原顺序），即使两侧宽度不同；单元格值保持原始数据类型；``self`` 与 ``other`` 均不被就地修改；并保留“一方有表头则另一方也必须要有”以及“双方都无表头时按数字列位置拼接”的说明。
  - 方法体：有表头分支改为显式 ``if self.headers:`` 依次遍历 `self.headers` 与 `other.headers` 逐列 `append_col`；无表头分支新增 ``else:``，用 `range(self.width)` / `range(other.width)` 配合 `get_col(index)` 逐列 `append_col`。头/高校验逻辑（`HeadersNeeded`、`InvalidDimensions`）保持不变。
- `tests/test_tablib.py`：新增三个 stack_cols 测试：
  - `test_column_stacking_without_headers`（无表头拼接）
  - `test_column_stacking_preserves_order_types_and_inputs`（有表头、不同宽度、顺序/类型/输入不变）
  - `test_column_stacking_without_headers_preserves_order_types`（无表头、不同宽度、顺序/类型/输入不变）

## 禁止项核对

- 依赖声明（pyproject.toml / tox.ini / tests/requirements.txt）未改动。
- 构建、lint、CI 配置（tox.ini、pytest.ini、.github/workflows、.pre-commit-config.yaml）未改动。
- `src/tablib/core.py` 中 stack_cols 以外的方法/属性未改动（diff 仅限 stack_cols 区域）。
- `tests/` 中与 stack_cols 无关的测试未改动。
- `docs/` 中 grep 无 `stack_cols` 说明，公开说明由 core.py docstring 承载，无需改动 docs/。

## 逻辑复核

- 顶部 ``if self.headers or other.headers:`` 保持：一方有、另一方无时抛 `HeadersNeeded`；双方均无时进入无表头分支。
- ``if self.height != other.height: raise InvalidDimensions`` 保持不变；无宽度相等校验，因此允许左右宽度不同。
- 有表头分支：`for column in self.headers` 先拼接 self 各列（原顺序），再 `for column in other.headers` 拼接 other 各列（原顺序），列顺序正确。
- 无表头分支：`range(self.width)` 先拼接 self 各列（数字顺序），再 `range(other.width)` 拼接 other 各列，列顺序正确。
- `self[column]` 返回 `[row[pos] for row in self._data]`、`get_col(index)` 返回 `[row[index] for row in self._data]`，均为新列表；`append_col` 写入新建的空 `Dataset`，不就地修改 self/other，单元格值按原值复制，类型保持。
- `new_headers = self.headers + other.headers`，双方均 None 时捕获 TypeError 置 None，结果无表头。
