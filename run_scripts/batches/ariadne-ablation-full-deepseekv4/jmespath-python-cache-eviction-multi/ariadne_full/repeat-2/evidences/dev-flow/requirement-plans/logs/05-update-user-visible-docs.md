# 05 - 更新用户可见说明（docs-only 轮）

- 时间：2026-12-05T16:58:00Z
- 计划动作：`updated`（在原 FIFO + 淘汰竞态 + 保留契约 + 自动化回归计划上修改）

## 本轮 task 分析

本轮 task（seq 7）为「更新用户可见的说明」，与前一轮「新增自动化回归」（seq 6，tests/test_parser.py）不同，本轮范围收紧为仅更新用户可见文档：

- 改动范围仅限 `CHANGELOG.rst` 或 `Parser.parse` 内的说明（docstring/文档）。
- 必须写明两点关键语义：
  1. FIFO 缓存命中时不提升该条目优先级（命中不改序、不因命中提升淘汰优先级）。
  2. 缓存淘汰失败（键已删除/迭代期间缓存变更/缓存已空等竞态）时直接返回已解析结果且不把缓存撑大（不写回缓存）。
- 约束：仅更新说明文档、不新增功能、不改动解析实现逻辑或依赖。
- 验证：本地 review + `python3 -m unittest tests.test_parser tests.test_search`，保存命令/退出码/结果；排除模拟编译/部署/功能测试/AB/CD；无需人工确认。

## 与既有计划的关系（修改，非复用/新建）

- 既有计划（seq 2~6）已累计：FIFO 有界缓存（REQ-1..3）、缓存仅属优化且竞争不影响结果（REQ-4）、改动范围与验证范围（REQ-5/6）、AB/CD 策略（REQ-7）、淘汰竞态处理（REQ-8）、保留解析器契约（REQ-9）、两类自动化回归与隔离约束（REQ-10/11/12）。
- 本轮在既有计划上新增需求 REQ-13（文档内容）、REQ-14（本轮 docs-only 范围），不删除既有需求与稳定 ID；将既有实现/测试/CHANGELOG 说明 TODO（TODO-1/2/3/6/7/8/9）标记为 done（基线已实现），新增 TODO-10（文档实现）并将 review/单测 TODO-4/5 更新为 docs-only 范围。

## 代码依据核实（只读）

- `jmespath/parser.py`：`parse()` 命中直接 `return cached`（不改序）；`_cache_expression()` 在 `len(_CACHE) >= _MAX_SIZE` 时先 `_free_cache_entries()`，失败即 `return`（不写回）；`_free_cache_entries()` 用 `next(iter(_CACHE))` + `pop(oldest_key, None)`，`except (StopIteration, RuntimeError)` 与 `pop(...) is None` 分别规避缓存已空、迭代期间变更、键已删除三类竞态。
- `tests/test_parser.py`：已含 TestParserCaching / TestParserEvictionRaceRegression / TestParserContractPreservation 三类回归（与 REQ-10/11/9 对应），基线已实现。
- `CHANGELOG.rst`：Unreleased 段已有 FIFO 与竞态两条高层说明；本轮需补充明确的两点关键语义、边界与兼容例子。

## 五项门禁自检

1. requirements_complete：14 项需求完整，新增 REQ-13/14 覆盖 docs 内容与 docs-only 约束。→ passed
2. acceptance_traceable：REQ-13→AC-13.1~13.6，REQ-14→AC-14.1~14.4，均可对应文档/命令/退出码证据。→ passed
3. todos_traceable：TODO-10→REQ-13/14/3/8/9；TODO-4→REQ-6/13/14（依赖 TODO-10）；TODO-5→REQ-6/13/14（依赖 TODO-4）；无孤儿/AB/CD TODO。→ passed
4. dependencies_valid：TODO-10（无依赖）→ TODO-4 → TODO-5，无环有序。→ passed
5. policy_preserved：docs_only、不新增功能、不改实现、不改依赖/测试；排除编译/部署/功能测试/AB/CD；既有需求/验收/TODO ID 与测试隔离政策保留未放宽。→ passed

## 结论

门禁五项全部 passed，plan_action=updated，invalidated_nodes 声明 `dev_flow_ablation/implement` 与 `dev_flow_ablation/ci_test` 旧证据失效。未生成 AB/CD TODO。
