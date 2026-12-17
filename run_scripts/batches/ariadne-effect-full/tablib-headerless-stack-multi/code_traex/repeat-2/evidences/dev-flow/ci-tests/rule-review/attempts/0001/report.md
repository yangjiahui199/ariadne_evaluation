# rule_review — 双无表头拼接成功

## 结论：passed

真实 `git diff` 仅涉及两个允许文件，无禁止目录/文件改动，无规则违规。

## 变更范围核对

- `src/tablib/core.py`：仅 `Dataset.stack_cols` 方法体及其 docstring 变更。
  - docstring：补充 “If neither Dataset has headers set, columns are stacked by their numeric position.”（并把 typo “than” 改为 “then”）。
  - 方法体：`headers` 为 None 时改用 `range(self.width)` / `range(other.width)` 配合 `self.get_col(index)` 逐列 `append_col`；有 headers 分支保持原逻辑。
- `tests/test_tablib.py`：新增 `test_column_stacking_without_headers`（无列名 stack_cols 测试），并保留 `test_stack_rejects_non_dataset` 等既有 stack 测试。

## 禁止项核对

- 依赖声明（pyproject.toml / tox.ini / requirements*.txt）未改动。
- `src/tablib/core.py` 中 stack_cols 以外的方法/属性未改动（diff 仅限 769~805 行区域）。
- `tests/` 中与 stack_cols 无关的测试未改动。
- 依赖、构建、lint、CI 配置与不相关行为保持不变。

## 公开说明核对（AC-6）

- stack_cols docstring 已同步说明无列名按数字列位置拼接。
- `docs/` 中 grep 无 `stack_cols` 相关说明，无需改动 docs/。

## 逻辑复核

- 顶部 `if self.headers or other.headers:` 在双方均无 headers 时为 False，不触发 `HeadersNeeded`；一方有、另一方无时仍抛 `HeadersNeeded`（AC-4 保持）。
- `if self.height != other.height: raise InvalidDimensions` 保持不变（AC-4 保持）。
- `new_headers = self.headers + other.headers`，双方 None 时 `None + None` 抛 TypeError，捕获后置 `new_headers = None`，结果仍无表头（AC-1）。
- 无 headers 分支用 `get_col(index)`（返回 `[row[index] for row in self._data]`，与 headers 无关）逐列 `append_col`；首个列在空 Dataset 上走 `else: self._data = [Row([row]) for row in col]`，后续列走 `row.insert(index, col[i])`，数字列位置拼接正确（AC-2）。
- 有 headers 分支逻辑与原始实现一致（AC-3 保持）。
