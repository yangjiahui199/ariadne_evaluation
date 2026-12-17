# implement 分析与实现日志

- 时间：2026-12-06T10:50:44Z
- 结论：updated（在已修复的无表头拼接分支上，为有表头及非法混合的既有行为补充显式回归测试，待 CI 验证）
- plan_id：tablib-stack-cols-headerless

## 前置与读取

1. 前置安装：artifacts/dev-flow/prepare/installation.json conclusion=succeeded，CLI 0.2.9、cli.snapshot_supported=true，前置满足。
2. 需求计划：artifacts/dev-flow/requirement-plans/ gate.passed=true，plan.json 含 REQ-1..REQ-8、AC-1..AC-13、TODO-1..TODO-5（TODO-4 为 ci_test 阶段）。最新 task 追加有表头及非法混合三种既有行为的显式回归测试要求。
3. 已有实现：stack_cols 已含 `self.headers is None and other.headers is None` 数字列位置分支；有表头路径（按列名取列、`new_headers = self.headers + other.headers`）与校验（TypeError / HeadersNeeded / InvalidDimensions）此前未改动，本 task 仅需显式回归测试。

## 本次实现内容

- src/tablib/core.py：无需改动。既有行为均已保持：
  - 双边表头：`new_headers = self.headers + other.headers`，按列名取列（先 self 后 other）。
  - 单边表头：`if self.headers or other.headers: if not self.headers or not other.headers: raise HeadersNeeded`。
  - 行数不匹配：`if self.height != other.height: raise InvalidDimensions`。
- tests/test_tablib.py（仅新增/更新 stack_cols 相关测试）：
  - `test_column_stacking` 增加显式断言 `column_stacked.headers == list(self.founders.headers) + list(to_join.headers)`。
  - 新增 `test_column_stacking_with_distinct_headers`：左右表头不同，验证先 self 后 other 的表头拼接与列顺序。
  - 新增 `test_column_stacking_one_sided_headers_raises`：左有右无、左无右有均 assertRaises(HeadersNeeded)。
  - 新增 `test_column_stacking_height_mismatch_raises`：无表头与有表头两种不同行数情形均 assertRaises(InvalidDimensions)。

## 门禁自检

- todos_implemented：passed（TODO-1/2/3/5 有代码依据，TODO-4 属 ci_test 保持 pending）
- diff_valid：passed（diff 仅 core.py stack_cols 与 test_tablib.py 相关用例）
- scope_valid：passed（review 快照对比基线仅 core.py/test_tablib.py 变化，added=[]、removed=[]）
- snapshot_recorded：passed（source.json 记录 source/test/review 快照与原始 CLI 响应）

按本次 task 要求不执行 pytest、本地 review 或覆盖率统计；这些由下游 ci_test 阶段执行。
