# rule_review — 有表头及非法混合的行为保持

## 结论：passed

真实 `git diff` 仅涉及两个允许文件，无禁止目录/文件改动，无规则违规。

## 变更范围核对

- `src/tablib/core.py`：仅 `Dataset.stack_cols` 方法体及其 docstring 变更，其余方法/属性未改动。
  - docstring：说明结果列保持 ``self`` 列在前、``other`` 列在后（各自原顺序），即使两侧宽度不同；单元格值保持原始数据类型；``self`` 与 ``other`` 均不被就地修改。明确：双方均有表头时沿用原表头拼接 ``self.headers + other.headers``；仅一侧有表头时抛 `HeadersNeeded`；行数（height）不一致时抛 `InvalidDimensions`；双方均无表头时按数字列位置拼接。
  - 方法体：保持校验顺序 `TypeError`（非 Dataset）→ `HeadersNeeded`（仅一侧有表头）→ `InvalidDimensions`（height 不一致）。有表头分支改为显式 ``if self.headers:`` 依次遍历 `self.headers` 与 `other.headers` 逐列 `append_col`；无表头分支新增 ``else:``，用 `range(self.width)` / `range(other.width)` 配合 `get_col(index)` 逐列 `append_col`。
- `tests/test_tablib.py`：新增六个 stack_cols 测试（全部与 stack_cols 相关）：
  - `test_column_stacking_without_headers`（双无表头按数字列位置拼接）
  - `test_column_stacking_preserves_order_types_and_inputs`（有表头、不同宽度、顺序/类型/输入不变）
  - `test_column_stacking_without_headers_preserves_order_types`（无表头、不同宽度、顺序/类型/输入不变）
  - `test_column_stacking_with_headers_keeps_header_concat`（双有表头沿用表头拼接）
  - `test_column_stacking_mixed_headers_raises_headers_needed`（一侧有表头抛 HeadersNeeded，双向）
  - `test_column_stacking_height_mismatch_raises_invalid_dimensions`（行数不匹配抛 InvalidDimensions，有/无表头两分支）

## 禁止项核对

- 依赖声明（pyproject.toml / tox.ini 等）未改动。
- 构建、lint、CI 配置（tox.ini、pytest.ini、.github/workflows、.pre-commit-config.yaml）未改动。
- `src/tablib/core.py` 中 stack_cols 以外的方法/属性未改动（diff 仅限 stack_cols 区域）。
- `tests/` 中与 stack_cols 无关的测试未改动。
- `docs/` 中 grep 无 `stack_cols` 说明，公开说明由 core.py docstring 承载，无需改动 docs/。

## 逻辑复核（REQ-3 重点）

- 校验顺序保持：`TypeError`（非 Dataset）→ `HeadersNeeded`（仅一侧有表头）→ `InvalidDimensions`（`self.height != other.height`，对有无表头两分支均生效）。
- 双有表头：`new_headers = self.headers + other.headers`（沿用原表头拼接），有表头分支按 `self.headers` 在前、`other.headers` 在后逐列 `self[column]`/`other[column]` 取列，列顺序与列内容保持。
- 仅一侧有表头：`if self.headers or other.headers: if not self.headers or not other.headers: raise HeadersNeeded`，两个方向均覆盖，且不返回部分拼接结果。
- 行数不匹配：`if self.height != other.height: raise InvalidDimensions`，先于任何拼接，对有表头与无表头分支均生效。
- 无表头分支不影响上述校验；结果 headers 保持 None。

## 与计划/实现一致性

- 与 `artifacts/dev-flow/requirement-plans/plan.json` 的 REQ-1/REQ-2/REQ-3 及 AC-1~AC-15 对齐；禁止项（依赖、构建/lint/CI 配置、stack_cols 以外代码、无关测试）均未触碰。
- 当前 review 快照 `d3a0edb01fa8936d7a351de973294efd5c1981688ee8a52491d1f580ccdacf73`，基线 `944f14b435fd2af37dbc81978fdf27f99a6c5b1cc3d88e2d3734875d8b5fd8e3`；差异仅 `src/tablib/core.py` 与 `tests/test_tablib.py`。
