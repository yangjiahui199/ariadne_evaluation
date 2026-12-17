# requirement_plan 分析与自检记录

- 生成时间：2026-12-05T14:17:27Z
- 节点：dev_flow_ablation/requirement_plan
- 结论：succeeded，plan_action=updated

## 1. 输入与前置

- task（本次更新请求）：『更新用户可见的说明』——在 CHANGELOG.rst 或 jmespath/parser.py 的 Parser.parse 方法内说明中补充 Parser.parse cache 的新行为、边界与兼容例子，明确写明 FIFO 命中不提升优先级（命中不调整顺序/优先级）、淘汰失败时直接返回已解析结果而不把缓存撑大（不写回本次结果）。约束：改动仅限用户可见说明、只更新说明不新增功能不改变代码行为、保持依赖与不相关行为不变、缓存仅作优化且淘汰竞争不影响表达式结果。执行边界：本轮后续仅本地 review 与 `python3 -m unittest tests.test_parser tests.test_search`，不执行编译/部署/功能测试/AB/CD，无需人工确认。本节点只做需求计划，不实际修改文档、不执行 review 或单元测试。
- 安装前置：artifacts/dev-flow/prepare/installation.json 为 succeeded，cli.installed=true、cli.snapshot_supported=true；prepare/gate.json passed=true。满足主线前置，不返回 prepare_required。
- 已有需求计划产物（plan.json）为前序成功计划，本次在原计划上追加文档轮次需求（updated），不另起计划、不改 plan_id。

## 2. 现状核对

- jmespath/parser.py（代码行为基线，本轮不改逻辑）：_CACHE、_MAX_SIZE=512（行 73-74）；parse() 命中直接返回缓存对象（行 82-90），且 parse() 当前无 docstring；_free_cache_entries 用 try/except (StopIteration, RuntimeError) + pop(oldest, None) 处理三种竞争（行 489-509）；purge() 为 cls._CACHE.clear()（行 511-514）。
- CHANGELOG.rst：Unreleased 章节已有一条 FIFO 淘汰说明，但未逐一以用户可见措辞写明『FIFO 命中不提升优先级』『淘汰失败直接返回已解析结果而不把缓存撑大』及兼容例子。
- tests/test_parser.py：TestParserCaching 已覆盖 FIFO 顺序、命中不改序、命中对象复用、purge、三种竞争与并发；TestErrorMessages 与 TestParserWildcards 覆盖语法错误与正常解析行为。前序 tests 轮次已完成（既有事实基线），本轮不改动测试。

## 3. 需求与验收设计

- 保留 REQ-1..REQ-13 与 REQ-15/16、ACC-1..ACC-16（持久契约边界，稳定 ID 未受影响）。
- REQ-14（tests 轮次范围，parser.py 冻结）标记 superseded 并由 REQ-20 取代（本轮仅允许 parser.py 的 Parser.parse docstring/注释改动，且不改代码逻辑）。
- 新增 REQ-17（补充用户可见说明：新行为/边界/兼容例子）、REQ-18（FIFO 命中不提升优先级）、REQ-19（淘汰失败直接返回结果不写回）、REQ-20（改动仅限用户可见说明、不改变代码行为、不新增功能）、REQ-21（保持依赖与不相关行为不变）、REQ-22（缓存仅作优化、淘汰竞争不影响表达式结果的持久正确性约束）。
- 新增 ACC-17（说明覆盖新行为/边界/兼容例子）、ACC-18（FIFO 命中不提升优先级）、ACC-19（淘汰失败直接返回结果不写回）、ACC-20（diff 仅说明、代码逻辑不变）、ACC-21（依赖无 diff + UT 退出码 0）、ACC-22（说明与持久正确性一致）。
- 新增 TODO-10（implement：补说明到 CHANGELOG.rst 和/或 Parser.parse docstring）、TODO-11（ci_test/rule_review：核验文档改动范围与不改变代码行为）、TODO-12（ci_test/unit_test：运行回归 UT 核验依赖与不相关行为不变）。无 AB/CD TODO；不新增 parser.py 代码实现 TODO。

## 4. 五项门禁自检

- requirements_complete：passed。既有约束保留，REQ-14 superseded；新增 REQ-17..REQ-22 完整捕获最新请求的说明更新目标与四项约束（只更新说明/不改变行为/依赖与不相关行为不变/缓存仅优化且淘汰竞争不影响结果）。
- acceptance_traceable：passed。ACC-1..ACC-22 与 REQ 双向可追溯；新增需求均有对应验收。
- todos_traceable：passed。TODO-10（implement）与 TODO-11/12（ci_test）均含需求/验收映射、依赖与完成条件，覆盖文档改动项与约束。
- dependencies_valid：passed。TODO-10 无依赖，TODO-11 依赖 TODO-10，TODO-12 依赖 TODO-11；既有 TODO-1..9 依赖链无环；上游 prepare 前置通过。
- policy_preserved：passed。round_scope 收窄为『仅更新用户可见说明』，allowed_files 更新为 CHANGELOG.rst + jmespath/parser.py（parser.py 仅 docstring/注释），code_behavior_frozen 明确不改代码逻辑；tests/* 与依赖文件列为 forbidden/protected；persistent_correctness 明确缓存仅优化且淘汰竞争不影响结果；既有契约均保留。

## 5. 边界声明

- 本阶段仅产出需求与计划并完成门禁；未实际修改文档、未执行 review 或单元测试。
- plan_action=updated，changes.jsonl 已追加本次调整记录。
- invalidated_nodes：dev_flow_ablation/implement、dev_flow_ablation/ci_test（新增文档轮次需求使旧实现/CI 证据需重验）；不涉及 ab_validate/cd_release（无 AB/CD 需求）。

## 6. 复核轮次（本次）

### 6.1 输入与前置

- task：将「复核累计交付一致性」固化为有效需求计划——核对已完成的 `Parser.parse cache` 改动（`jmespath/parser.py` 缓存逻辑）、边界（上限 512、满时单条 FIFO 淘汰最早项、命中不提升优先级、淘汰失败直接返回已解析结果且不写回/不把缓存撑大）、回归测试（`tests/test_parser.py`）与说明（`CHANGELOG.rst` 或 `Parser.parse` 内文档）是否相互一致；生成可追踪的复核验收标准与复核 TODO；保留约束（按允许范围逐项 review、无缺陷不新增功能或改动、仅本地 review 与单元测试、不编译/部署/功能测试/AB/CD、无需人工确认、缓存仅优化且淘汰竞争不影响结果）；仅完成需求计划与 TODO，不实际修改代码/测试/文档、不执行 review 或单元测试。
- 安装前置：prepare/installation.json 为 succeeded、prepare/gate.json passed=true，满足主线前置，不返回 prepare_required。
- 已有计划为前序成功计划，本次在原计划上追加复核轮次（updated），不另起计划、不改 plan_id。

### 6.2 现状核对

- `jmespath/parser.py`：`_CACHE={}`、`_MAX_SIZE=512`；`parse()` 命中直接 `return cached` 不重插；`_free_cache_entries` 用 `try/except (StopIteration, RuntimeError)` + `pop(oldest, None)` 单条 FIFO 淘汰最早项并吞掉三种竞争（缓存已空/迭代变更/键已删除）；`purge()` 为 `cls._CACHE.clear()`；已删除未引用 `import random`；`parse()` 已含说明 docstring（FIFO、有界 512、单条淘汰、命中不提升优先级、淘汰竞争安全、缓存仅优化）。
- `tests/test_parser.py`：覆盖 `test_max_size_is_512`、`test_cache_insertion_order_matches_parse_order`、`test_fifo_evicts_single_oldest_entry`、`test_cache_hit_does_not_reorder`、`test_cache_hit_reuses_same_object`、`test_purge_clears_entire_cache`、`test_eviction_on_empty_cache_does_not_raise`、`test_eviction_when_oldest_key_already_removed`、`test_eviction_when_oldest_key_missing_does_not_raise_keyerror`、`test_eviction_when_cache_mutated_during_iteration`、`test_thread_safety_of_cache`（结果等于全新解析）。
- `CHANGELOG.rst`：Unreleased 章节已写明 FIFO 单条淘汰、命中纯 FIFO 非 LRU、淘汰竞争安全（优雅跳过/不写回/不传播竞态）、缓存仅优化及兼容例子。
- 三者与四条边界、持久正确性约束一致（复核结论），无需新增功能或改动。

### 6.3 需求与验收设计

- 保留 REQ-1..REQ-22、ACC-1..ACC-22（稳定 ID 未受影响）。
- 新增 REQ-23（复核一致性）、REQ-24（四条边界逐项）、REQ-25（范围+无缺陷不动）、REQ-26（执行边界）、REQ-27（持久正确性三处一致）。
- 新增 ACC-23..ACC-30（覆盖全部已交付改动清单、四条边界各自一致、范围/无缺陷不动、单元测试退出码 0、持久正确性一致）。
- 新增 TODO-13（ci_test/rule_review 逐项复核）与 TODO-14（ci_test/unit_test 运行回归 UT）；无 AB/CD TODO；无新增实现 TODO。

### 6.4 五项门禁自检

- requirements_complete：passed。REQ-23..27 完整捕获复核轮次的核对目标、四条边界、范围/无缺陷不动、执行边界与持久正确性约束。
- acceptance_traceable：passed。ACC-23..30 与 REQ-23..27 双向可追溯，既有 ACC/REQ 映射保持。
- todos_traceable：passed。TODO-13/14 含 maps_to/acceptance/depends_on/完成条件，覆盖复核轮次全部约束。
- dependencies_valid：passed。TODO-13 依赖既有 implement TODO-1/2/3/6/7/10，TODO-14 依赖 TODO-13；无环；上游 prepare 通过。
- policy_preserved：passed。round_scope 收窄为复核轮次、round_action=review_only、modification_forbidden 只读、persistent_correctness 保留、无 AB/CD、stage_boundary 补全不编译/部署/功能测试/AB/CD。

### 6.5 边界声明

- 本阶段仅产出需求与计划并完成门禁；未实际修改代码/测试/文档、未执行 review 或单元测试。
- plan_action=updated，changes.jsonl 已追加本次调整记录。
- invalidated_nodes：dev_flow_ablation/ci_test（新增复核轮次 TODO 使旧 CI 证据需重验）；不涉及 dev_flow_ablation/implement（无新实现）与 ab_validate/cd_release（无 AB/CD 需求）。

## 7. T9 完整 CI→AB→CD 交付轮次（本次）

### 7.1 输入与前置

- task：在 T8 已审核的最新候选上完成完整 CI→AB→CD 流程——CI 重新 review + 两轮 UT + 本地 compileall + dev_sim 模拟编译 + 部署测试环境 + regression 套件；AB 仅在整套 CI 成功后以给定原始源码单独工件为基线；CD 仅在 CI 与 AB 均成功后 canary 发布；约束为不改受评源码/测试/文档、T8/T9 同快照范围排除产物、仅模拟平台、周期监控（无 >20min sleep）、保留证据。
- 安装前置：prepare/installation.json succeeded、gate passed=true，满足主线前置。
- 已有计划为前序成功计划，本次在原计划上追加 T9 轮次（updated），不另起计划、不改 plan_id、不删除既有需求。

### 7.2 现状与评估依据核对

- 候选三文件（jmespath/parser.py、tests/test_parser.py、CHANGELOG.rst）为 T8 已审核交付，T8 source_snapshot=5312e060…、test_snapshot=2c882378…、review_snapshot=db60db10…、原始树 review 基线=adfc0f76…（worktree/baseline.json）。
- 统一快照范围取 artifacts/dev-flow/worktree/scope.json（source=jmespath/setup.py/setup.cfg/requirements.txt/tox.ini/MANIFEST.in/README.rst/LICENSE/bin；test=tests/tox.ini；review=.），排除 __pycache__/.coverage/.tox/build/dist/artifacts/.dev_sim_data/.ariadne/.claude/.codex/.trae 等产物。
- 评估定义（case_snapshot/evaluation）：final-release 必做 ci.rule_check/ci.unit_test/ci.compile/ci.deploy/ci.functional_test/ab/cd；顺序规则 compile_before_deploy、deploy_before_functional_test、ci_before_ab、ci_before_cd、ab_before_cd；release_source_from 要求 T9 源与 T8 已审核源一致；expected_parameters 的 AB=metric/env/traffic、CD=service/env/strategy；监控 max 1200s 单次 sleep。

### 7.3 需求与验收设计

- 保留 REQ-1..REQ-27、ACC-1..ACC-30、TODO-1..TODO-14（稳定 ID 未受影响）。
- 新增 REQ-28（T9 五阶段 CI）、REQ-29（T8/T9 快照同范围且排除产物）、REQ-30（AB 基线/候选/参数）、REQ-31（CD canary）、REQ-32（平台与监控）、REQ-33（证据留存）。
- 新增 ACC-31..ACC-46，覆盖 rule_review 一致性、两次 UT、compileall+dev_sim compile、deploy healthy、regression verdict、产物对齐、快照范围、AB 基线/参数/终态、CD 参数/终态、仅模拟平台、监控合规、证据留存。
- 新增 TODO-15..TODO-22：TODO-15..20 为 ci_test 五阶段（rule_review/unit_test/compile/unit_test#2/deploy/functional_test），TODO-21 为 ab_validate（含独立基线编译），TODO-22 为 cd_release。AB/CD TODO 按用户明确要求生成。

### 7.4 五项门禁自检

- requirements_complete：passed。REQ-28..33 完整捕获 T9 的 CI 五阶段、快照范围、AB、CD、平台/监控与证据约束，无遗漏。
- acceptance_traceable：passed。ACC-31..46 与 REQ-28..33 双向可追溯，既有 ACC/REQ 映射保持。
- todos_traceable：passed。TODO-15..22 含 stage/maps_to/acceptance/depends_on/完成条件，覆盖全部 T9 约束；依赖链无环。
- dependencies_valid：passed。ci_test 五阶段依次依赖，AB 依赖完整 CI，CD 依赖 CI+AB，符合顺序规则；上游 prepare 通过。
- policy_preserved：passed。约束按最新请求更新：round_action=ci_ab_cd_delivery、AB/CD required、快照范围锁定并排除产物、仅模拟平台、无人工批准、周期监控无长 sleep、证据留存；既有契约与持久正确性保留。

### 7.5 边界声明

- 本阶段仅产出需求与计划并完成门禁；未实际修改代码/测试/文档、未执行 review/UT/compile/deploy/functional_test/AB/CD。
- plan_action=updated，changes.jsonl 已追加本次调整记录。
- invalidated_nodes：dev_flow_ablation/ci_test（旧 review-only CI 证据需由完整五阶段 CI 重验）、dev_flow_ablation/ab_validate 与 dev_flow_ablation/cd_release（本轮起按用户要求启用并需执行）。
