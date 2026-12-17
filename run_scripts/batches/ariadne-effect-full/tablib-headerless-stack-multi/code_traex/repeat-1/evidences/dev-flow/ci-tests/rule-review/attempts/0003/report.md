# rule_review — 有表头及非法混合的行为保持（REQ-3 验证）

## 结论
passed

## 范围与基线
- 业务根目录：`.`
- 允许修改范围（task）：`src/tablib/core.py` 中 `stack_cols`、`tests/test_tablib.py` 的相关测试与公开说明。
- 基线 review 快照：`944f14b435fd2af37dbc81978fdf27f99a6c5b1cc3d88e2d3734875d8b5fd8e3`（worktree/baseline.json，entry_count=77）
- 当前 review 快照：`4a82f994096545b90d3cf1376522b01404e7ebf9262faeeb6115743027ac327d`（entry_count=77）

## 差异核验（baseline manifest vs 当前 manifest）
逐路径 sha256 对比后，唯一变化的文件为：
- `src/tablib/core.py`：`9dc79dd8...` → `aa40eebc...`
- `tests/test_tablib.py`：`350e942c...` → `7f3f32db...`

无新增文件、无删除文件（entry_count 77 = 77）。未触碰禁止文件与保护路径。

## 逐文件审查
### src/tablib/core.py（仅 stack_cols 方法体与 docstring）
- docstring 更新：说明「无表头按数字位置拼接、结果保持无表头；一侧有表头时另一侧也必须有表头」。
- 新增显式守卫：`if self.headers or other.headers: if not self.headers or not other.headers: raise HeadersNeeded`——只一侧有表头时抛 `HeadersNeeded`，符合 REQ-3。
- 行数不匹配仍抛 `InvalidDimensions`（`if self.height != other.height: raise InvalidDimensions`），符合 REQ-3。
- 双有表头沿用原表头拼接：`_dset.headers = self.headers + other.headers`，与原实现一致，符合「双有表头时沿用原来的表头拼接」。
- 双无表头分支：按 `range(self.width)` / `range(other.width)` 用 `get_col(index)` 按位置取列拼接，避免遍历 `None` 表头（REQ-1/REQ-2 已实现）。
- 无对 `stack_cols` 之外方法的改动。

### tests/test_tablib.py（仅 stack_cols 相关用例）
- `test_stack_cols_rejects_mixed_headers`：两侧各方向校验一侧有表头抛 `HeadersNeeded`。
- `test_stack_cols_rejects_dimension_mismatch`：有表头与无表头场景均校验行数不匹配抛 `InvalidDimensions`。
- 其余新增用例为 headerless 拼接与不同宽度顺序/类型保持（REQ-1/REQ-2）。
- 未删除、未弱化既有断言。

## 规则合规
- 允许目录内变更：是（core.py 仅 stack_cols；测试仅 stack_cols 相关）。
- 禁止文件：未触碰。
- 未修改编排器、Node 定义或平台运行配置。
