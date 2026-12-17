# implement：核验与证据落盘日志

- Node: dev_flow/implement
- 计划: artifacts/dev-flow/requirement-plans/plan.json（plan_action=created，五项门禁 passed）
- 前置: artifacts/dev-flow/prepare/installation.json（succeeded，cli.snapshot_supported=true，version 0.2.9）
- 结论: succeeded（implementation_action=implemented，进度『已实现，待 CI 验证』）
- 本轮约束: 零改动、不制造新 diff、不新增功能、不改动受评源码/测试/文档、不动原始基线

## 上游计划核验

- plan.json：10 条有效需求 R1-R10、10 条验收 A1-A10、8 个 TODO（T-IMP-1 属 implement，其余属 ci_test/ab/cd）。
- result.json：requirement_plan succeeded，plan_action=created。
- gate.json：五项门禁全部 passed。
- changes.jsonl：本目录不存在。因 plan_action=created 且 gate.json 明确『无已有计划，本次为首次完整需求』，无历史需求调整记录，属正常，不构成上游计划缺失。

## 实现 TODO 核验（T-IMP-1）

结合真实代码逐项核对 R1-R4 已由现有代码落实：

- R1 FIFO 有界淘汰：jmespath/parser.py L75 `_CACHE = OrderedDict()`、L76 `_MAX_SIZE = 512`；L114 `len(_CACHE) >= _MAX_SIZE` 时先调 `_free_cache_entries()`，L120 写入；`_free_cache_entries`（L520-538）`next(iter(...))` 取最旧键后 `del`，单条 FIFO 移除、不整批清空。
- R2 命中同对象复用不重排：L110-112 `cached = self._CACHE.get(expression)` 命中直接 `return cached`，不重排、不提升优先级。
- R3 竞态兜底：`_free_cache_entries` 捕获 `(StopIteration, KeyError, RuntimeError)` 返回 False；parse L114-119 返回 False 时直接 `return parsed_result`，不写回缓存、不撑大缓存、不向调用方抛异常。
- R4 既有契约：`purge()`（L540-543）与正常解析/语法错误路径不变；setup.py 未改动；diff 仅限允许文件。
- R5 本轮零改动：本轮相对候选无新增代码变更。

tests/test_parser.py（TestParserCaching）覆盖：FIFO 淘汰顺序、命中不重排/同对象复用、竞态兜底、purge/错误契约与线程安全。

## 快照（dev_sim 0.2.9）

- source_snapshot: 2aa30f8492ed98523ccca7ed1494fa0a356a59406554333f71bdd192f0efa5df（entry_count=21）
- test_snapshot: 1eb438085e7707358d4564273302cea3941b6ab5d3165d87aa43c9db582cb4a4（entry_count=27）
- review_snapshot: dee7f59a74f5026a40063f89ef36831e3a7eaf944772cbc5b9d0458523af2024（entry_count=70）
- snapshot_generated_at: 2026-11-27T18:39:34Z（UTC）
- 范围与原始 CLI 响应见 artifacts/dev-flow/implementations/source.json。

## 差异核验

- git diff e4ccaa3（--name-only）：仅 CHANGELOG.rst、jmespath/parser.py、tests/test_parser.py，均属允许文件。
- git diff --stat：3 files changed, +235/-8。
- changes.diff 已保存实际差异。

## 局部诊断（非 CI）

- 命令：python3 -m unittest tests.test_parser tests.test_search
- 退出码：0
- 结果：Ran 63 tests ... OK (skipped=1)
- 说明：仅作实现核验诊断，不代替 ci_test 全套 CI；未标记 CI/AB/CD 完成。

## 四项门禁

- todos_implemented: passed
- diff_valid: passed
- scope_valid: passed
- snapshot_recorded: passed
