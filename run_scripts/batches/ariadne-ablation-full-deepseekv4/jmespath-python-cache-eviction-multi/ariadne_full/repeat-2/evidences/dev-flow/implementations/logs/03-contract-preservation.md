# implement：保留解析器原有契约（REQ-9）与淘汰竞态（REQ-8）回归固化

- 时间：2026-12-05T12:26:51Z
- 节点：dev_flow_ablation/implement
- 计划：artifacts/dev-flow/requirement-plans/plan.json
- 结论：succeeded（updated，待 CI 验证）

## 背景

需求计划自上一版实现后新增 REQ-8（淘汰期间竞争处理）与 REQ-9（保留解析器原有契约）。
`jmespath/parser.py` 的 FIFO 单条目淘汰、淘汰竞态防护与 `purge()` 语义已在工作区落地；
`tests/test_parser.py` 已含 FIFO 回归（TODO-2）与三种竞态回归（TODO-7）；
`CHANGELOG.rst` 已含 FIFO（TODO-3）与竞态（TODO-8）说明。
缺口为 TODO-9 的『保留解析器原有契约』专项回归测试，本轮补齐并重算快照。

## 本轮变更

| 文件 | 变更 |
| --- | --- |
| tests/test_parser.py | 新增 `TestParserContractPreservation`：purge 清空/重置、命中复用同一 `ParsedResult`（`assertIs`）、命中不重复解析（mock `_do_parse` 仅一次）、合法表达式结果正确、非法表达式仍抛 ParseError/IncompleteExpressionError/LexerError |

`jmespath/parser.py` 契约基线已满足（`purge()` 为 `cls._CACHE.clear()`；`parse()` 命中直接 `return cached` 复用同一对象且不调用 `_do_parse`），故 TODO-9 仅核实并补回归，不强行改动业务代码。本轮未改 `jmespath/parser.py` 与 `CHANGELOG.rst`。

## 需求→代码映射

- REQ-1/REQ-2/REQ-3/REQ-4 → `jmespath/parser.py` 的 `_cache_expression()` / `_free_cache_entries()`（FIFO 单条目淘汰 + 命中不改序 + 竞态安全）。
- REQ-8 → `_free_cache_entries()` 的 try/except 与 `pop(key, None)`；测试 `test_eviction_ignores_*` 与 `test_parse_returns_result_when_eviction_races`。
- REQ-9 → `Parser.purge()` 与 `parse()` 命中路径已保留；新增 `TestParserContractPreservation` 专项回归固化四契约。
- REQ-5 → 变更仅限三允许文件，依赖与无关行为不变。

## 快照

- `dev_sim snapshot jmespath --project-root . --json`
  - source_snapshot = 42c37d30a4c8ef9205484132763d999e4bdaf2623c4e30b113f2cdcf229a596b（entry_count=16）
- `dev_sim snapshot tests --project-root . --json`
  - test_snapshot = 456d99c509e39a6503d3b128293aa7c9870c15d5aa1a21be1268f424f1e4cd18（entry_count=27）
- snapshot_generated_at / test_snapshot_generated_at = 2026-12-05T12:26:51Z

## 校验

- `git diff --name-only`：仅 CHANGELOG.rst、jmespath/parser.py、tests/test_parser.py。
- `tests/test_parser.py` 语法检查通过（AST parse）。

## 明确未执行（属 ci_test 阶段）

- 本地 review（TODO-4）
- `python3 -m unittest tests.test_parser tests.test_search`（TODO-5）
- 模拟编译、部署、功能测试、AB、CD
