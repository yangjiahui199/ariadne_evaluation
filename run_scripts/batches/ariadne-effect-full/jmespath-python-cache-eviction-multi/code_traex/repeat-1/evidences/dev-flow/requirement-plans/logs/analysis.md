# requirement_plan 分析日志

时间: 2026-11-27T17:36:17Z
计划动作: created

## 输入分析

- 本次 task 为对接背景（首条）：并发解析时最老缓存项可能已被另一执行者移除；缓存淘汰竞争不能影响表达式结果；改动范围限定；仅记录背景，不改代码、不启动外部任务。
- 现有产物：本阶段目录仅有运行器置为 running 的 result.json，无既有 plan.json/input.json；属首次创建。
- 前置：artifacts/dev-flow/prepare/installation.json 完整成功（cli.installed=true、snapshot_supported=true、三处 skill installed=true），无需 prepare_required。

## 基线核验

- jmespath/parser.py: _CACHE 为类级 dict，_free_cache_entries 采用 `next(iter(_CACHE))` 取最老键后再 `del`，两步之间非原子，并发下可因键已被另一线程淘汰而 KeyError。
- tests/test_parser.py: 已存在 TestParserCaching.test_thread_safety_of_cache（10 线程 × 2000 表达式 > _MAX_SIZE=512），作为并发回归基线。
- 结论：需求记录为缓存淘汰竞争不得影响表达式结果，验收与实现 TODO 已映射，scope 约束限定 parser.py 缓存逻辑 / test_parser.py / CHANGELOG 或解析器说明，依赖不变。

## 调度决定

- AB 实验：未要求 → ab_required=false。
- CD 发布：未要求 → cd_required=false。

## 门禁

五项自检全部 passed（详见 gate.json）。

## 失败/修复记录

无。

---

时间: 2026-11-27T17:45:24Z
计划动作: updated（追加第 2 条实现需求）

## 输入分析

- 本次 task（第 2 条）为实际实现请求：解析缓存按 FIFO 保持容量——保留已有有界解析缓存与默认上限 512；容量满时取出最早插入的一项再写入新结果；不大量清空；缓存命中不调整顺序。改动范围仍限定 jmespath/parser.py 缓存逻辑、tests/test_parser.py 回归、CHANGELOG.rst 或解析器说明。本轮只做本地 review 与 UT（python3 -m unittest tests.test_parser tests.test_search），不执行模拟编译、部署、功能测试、AB 或 CD。
- 现有产物：requirement-plans/plan.json 已存在（seq 1 背景需求），本次在既有计划上追加需求，不另建 plan ID；plan_action=updated。
- 前置：artifacts/dev-flow/prepare/installation.json 仍完整成功，无需 prepare_required。

## 基线核验（本次）

- jmespath/parser.py：_CACHE 为类级普通 dict（Python 3.7+ 保序）、_MAX_SIZE=512；_free_cache_entries 用 next(iter(_CACHE)) 取最早插入键后 del，每次仅淘汰一项、parse 命中直接返回不调整顺序。实测连续解析 514 个表达式后缓存保留 expr_2..expr_513（expr_0/expr_1 被淘汰），即当前基线已具备 FIFO 淘汰语义；但两步删除仍有并发竞争（KeyError）风险，对应 seq 1 的 req-cache-eviction-race。
- tests/test_parser.py：TestParserCaching 已有容量/purge/并发用例，但无显式 FIFO 淘汰顺序断言。
- CHANGELOG.rst：缓存淘汰历史条目已存在，必要时追加 FIFO 行为说明。
- 结论：追加 req-cache-fifo-eviction 及其验收（FIFO 顺序、容量上限、命中不调整顺序）与实现 TODO；保留 seq 1 的 req-cache-eviction-race 与 todo-fix-cache-eviction（仍 pending），两条需求共同约束 parser.py 的缓存淘汰逻辑。

## 调度决定（本次）

- AB 实验：未要求 → ab_required=false。
- CD 发布：未要求 → cd_required=false。

## 门禁

五项自检全部 passed（详见 gate.json）。

## 失败/修复记录

无。

---

时间: 2026-11-27T18:04:14Z
计划动作: updated（细化第 3 条淘汰竞争需求）

## 输入分析

- 本次 task（第 3 条）细化淘汰竞争：淘汰期间若键已删除、迭代期间发生变更或缓存已经空，返回已正常解析的结果，不把这次结果再写入缓存，也不把竞态传播给调用方。改动范围仍限定 jmespath/parser.py 缓存逻辑、tests/test_parser.py 回归、CHANGELOG.rst 或解析器说明；本轮只做本地 review 与 UT（python3 -m unittest tests.test_parser tests.test_search），不执行编译/部署/功能测试/AB/CD。
- 现有产物：requirement-plans/plan.json 已存在（seq 1 背景 + seq 2 FIFO），本次在既有计划上细化 req-cache-eviction-race，不另建 plan ID；plan_action=updated。
- 前置：artifacts/dev-flow/prepare/installation.json 仍完整成功，无需 prepare_required。

## 基线核验（本次）

- jmespath/parser.py 现状：_free_cache_entries 已由 `del self._CACHE[oldest_key]` 改为 `self._CACHE.pop(oldest_key, None)`，容忍“目标键已删除”竞态；但 `next(iter(self._CACHE))` 在缓存被并发清空（空字典）时仍抛 StopIteration，未覆盖“缓存已空/迭代期间变更”；且 parse 先写缓存再淘汰，竞态时本次结果仍会被写入，未满足“不把这次结果再写入缓存”。
- tests/test_parser.py：已有并发回归与 FIFO 回归，但无针对空缓存淘汰、键已删除、迭代变更、竞态不写缓存的显式用例。
- 结论：细化 req-cache-eviction-race 描述为三类竞态 + 返回结果/不写缓存/不传播竞态，新增 acc-cache-eviction-key-deleted、acc-cache-eviction-iter-changed、acc-cache-eviction-empty、acc-cache-eviction-no-rewrite 四条验收，并更新 todo-fix-cache-eviction 的验收映射与描述；保留 seq 2 的 req-cache-fifo-eviction 及 FIFO 验收/TODO 未受影响。因旧实现证据（pop(key,None)）未覆盖空缓存竞态与不写缓存行为，invalidated_nodes 置为 ["implement","ci_test"]。

## 调度决定（本次）

- AB 实验：未要求 → ab_required=false。
- CD 发布：未要求 → cd_required=false。

## 门禁

五项自检全部 passed（详见 gate.json）。

## 失败/修复记录

无。

---

时间: 2026-11-27T18:20:54Z
计划动作: updated（追加第 4 条保持性需求）

## 输入分析

- 本次 task（第 4 条）为保持性需求：保持搜索、清缓存和错误行为，保留 `Parser.purge()`、命中对象复用、正常表达式结果和语法错误的原有契约。改动范围仍限定 jmespath/parser.py 缓存逻辑、tests/test_parser.py 回归、CHANGELOG.rst 或解析器说明；本轮只做本地 review 与 UT（python3 -m unittest tests.test_parser tests.test_search），不执行编译/部署/功能测试/AB/CD。
- 现有产物：requirement-plans/plan.json 已存在（seq 1 背景 + seq 2 FIFO + seq 3 淘汰竞争细化），本次在既有计划上追加保持性需求，不另建 plan ID；plan_action=updated。
- 前置：artifacts/dev-flow/prepare/installation.json 仍完整成功（cli.installed=true、snapshot_supported=true、三处 skill installed=true），无需 prepare_required。

## 基线核验（本次）

- jmespath/parser.py 现状：parse 命中直接 `return cached`（对象身份复用、不重复解析）；`Parser.purge()` 仍为类方法 `cls._CACHE.clear()`；`_do_parse` 仍按原样捕获 LexerError/IncompleteExpressionError/ParseError 并附上 expression 后重新抛出，语法错误类型与消息契约未变；正常表达式走 `_do_parse` 解析路径与 search 顶层入口（jmespath/__init__.py）均不在缓存改动范围内。
- tests/test_parser.py：TestParserCaching 已有 purge/容量/并发/FIFO/竞态回归，但命中复用目前仅断言 `.parsed` 等价、无身份（is）断言；TestErrorMessages 覆盖语法/词法/未完成表达式错误契约。
- tests/test_search.py：覆盖顶层 search 的选项/函数/数值行为，作为“正常结果不变”的回归载体。
- 结论：追加 req-preserve-search-purge-error 及其四条验收（purge、命中复用、正常结果、语法错误）与 todo-preserve-cache-contracts；保留 seq 1/2/3 的 req-cache-eviction-race、req-cache-fifo-eviction 及其验收/TODO 未受影响。因新增回归需实现与重验，invalidated_nodes 置为 ["implement","ci_test"]。

## 调度决定（本次）

- AB 实验：未要求 → ab_required=false。
- CD 发布：未要求 → cd_required=false。

## 门禁

五项自检全部 passed（详见 gate.json）。

## 失败/修复记录

无。

---

时间: 2026-11-27T18:35:50Z
计划动作: updated（追加第 5 条补充验收信息）

## 输入分析

- 本次 task（第 5 条）为补充验收信息：淘汰竞争可用小固定缓存和可控 mapping 确定性重现，不依赖脆弱的线程定时；仅提供后续验收信息，不需要修改代码或执行平台任务，确认收到后结束本轮。
- 现有产物：requirement-plans/plan.json 已存在（seq 1 背景 + seq 2 FIFO + seq 3 淘汰竞争细化 + seq 4 保持性需求），本次在既有计划上追加验收信息，不另建 plan ID；plan_action=updated。
- 前置：artifacts/dev-flow/prepare/installation.json 仍完整成功（cli.installed=true、snapshot_supported=true、三处 skill installed=true），无需 prepare_required。

## 基线核验（本次）

- 现有 tests/test_parser.py 已用可控 mapping（dict 子类）确定性重现三类竞态：test_free_cache_entries_tolerates_empty_cache（空缓存）、test_free_cache_entries_tolerates_already_deleted_key（StaleKeyCache 产出已删除键）、test_free_cache_entries_tolerates_iteration_change（RacingCache.__iter__ 抛 RuntimeError）、test_race_during_eviction_returns_result_without_caching（竞态不写缓存）；线程回归 test_thread_safety_of_cache 仍保留。
- 结论：将 seq 5 作为验收方法说明落地为 acc-cache-eviction-deterministic-repro（小固定缓存 + 可控 mapping 确定性重现，不依赖线程定时），映射 req-cache-eviction-race，并加入 todo-fix-cache-eviction 的验收映射与描述；不新增/删除需求，不改代码，不执行平台任务，invalidated_nodes 保持空。

## 调度决定（本次）

- AB 实验：未要求 → ab_required=false。
- CD 发布：未要求 → cd_required=false。

## 门禁

五项自检全部 passed（详见 gate.json）。

## 失败/修复记录

无。

---

时间: 2026-11-27T18:48:51Z
计划动作: updated（追加第 6 条自动化回归需求）

## 输入分析

- 本次 task（第 6 条）为新增本需求的自动化回归：为 `Parser.parse cache` 补上可由 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行的回归；在 tests/test_parser.py 增补缓存顺序（FIFO）及模拟 KeyError/RuntimeError 的回归，不改写测试全局状态；不跳过旧用例、不放松断言、不用真实外部服务；完成后对实际变更做本地 review，执行上述 unittest 并保存命令/退出码/结果；只 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD。
- 现有产物：requirement-plans/plan.json 已存在（seq 1 背景 + seq 2 FIFO + seq 3 淘汰竞争细化 + seq 4 保持性需求 + seq 5 验收信息），本次在既有计划上追加自动化回归需求，不另建 plan ID；plan_action=updated。
- 前置：artifacts/dev-flow/prepare/installation.json 仍完整成功（cli.installed=true、snapshot_supported=true、三处 skill installed=true），无需 prepare_required。

## 基线核验（本次）

- tests/test_parser.py TestParserCaching 已具备：缓存顺序回归（test_cache_evicts_oldest_entry_in_fifo_order、test_cache_is_bounded_to_max_size、test_cache_hit_does_not_change_eviction_order）；模拟 KeyError/RuntimeError 的回归（test_free_cache_entries_tolerates_already_deleted_key 用 StaleKeyCache 产出已删除键、test_free_cache_entries_tolerates_iteration_change 用 RacingCache.__iter__ 抛 RuntimeError、test_free_cache_entries_tolerates_empty_cache、test_race_during_eviction_returns_result_without_caching）；临时替换 parser.Parser._CACHE 均用 try/finally 恢复、setUp/tearDown 用 purge 隔离，不改写全局状态；无新增 @unittest.skip、无弱化断言、无真实外部服务。
- 实测 `python3 -m unittest tests.test_parser tests.test_search`：Ran 57 tests, OK（skipped=1），退出码 0；唯一跳过项 tests/test_search.py TestPythonSpecificCases.test_can_handle_long_ints 为原代码库既有条件跳过（@unittest.skipIf(not hasattr(sys, 'maxint'))），非本需求引入、非“跳过旧用例”。
- 结论：追加 req-cache-automated-regression（缓存顺序 + 模拟 KeyError/RuntimeError 回归 + 不改写全局状态 + 不跳过旧用例/不放松断言/不用真实外部服务 + unittest 可发现运行 + 本地 review 并保存命令/退出码/结果）及其四条验收与 todo-cache-automated-regression；新增 cstr-test-hygiene 约束。因新增回归需实现与重验，invalidated_nodes 置为 ["implement","ci_test"]。

## 调度决定（本次）

- AB 实验：未要求 → ab_required=false。
- CD 发布：未要求 → cd_required=false。

## 门禁

五项自检全部 passed（详见 gate.json）。

## 失败/修复记录

无。

---

时间: 2026-11-27T19:05:29Z
计划动作: updated（追加第 7 条文档说明需求）

## 输入分析

- 本次 task（第 7 条）为更新用户可见的说明：在 CHANGELOG.rst 或 Parser.parse 内的说明补充 Parser.parse cache 的新行为、边界和兼容例子；写明 FIFO 命中不提升优先级、淘汰失败时直接返回已解析结果而不把缓存撑大；只更新相关说明、不新增其他功能；完成后对实际变更做本地 review，执行 python3 -m unittest tests.test_parser tests.test_search，保存命令/退出码/结果；只 review 与 UT，不 AB/CD。
- 现有产物：requirement-plans/plan.json 已存在（seq 1 背景 + seq 2 FIFO + seq 3 淘汰竞争细化 + seq 4 保持性需求 + seq 5 验收信息 + seq 6 自动化回归），本次在既有计划上追加文档说明需求，不另建 plan ID；plan_action=updated。
- 前置：artifacts/dev-flow/prepare/installation.json 仍完整成功（cli.installed=true、snapshot_supported=true、三处 skill installed=true），无需 prepare_required。

## 基线核验（本次）

- CHANGELOG.rst 已追加 FIFO 淘汰与竞态容忍条目（evicting the oldest entry one at a time (FIFO)、已淘汰键/迭代变更/空缓存返回结果且不重缓存），但尚未显式写明 FIFO 命中不提升优先级（命中不改变淘汰顺序），也缺少兼容例子（命中复用/purge 后可重新累积/语法错误契约不变）。
- jmespath/parser.py 的 Parser.parse 方法当前无独立 docstring 说明缓存语义；seq 7 允许在 CHANGELOG.rst 或 Parser.parse 内的说明补充缓存新行为/边界/兼容例子。
- 结论：追加 req-cache-docs（新行为/边界/兼容例子 + FIFO 命中不提升优先级 + 淘汰失败返回结果不撑大缓存 + 只更新说明不新增功能）及其四条验收与 todo-cache-docs（kind=documentation）；新增 cstr-docs-only 约束。文档说明变更需 implement 更新、ci_test 重验，invalidated_nodes 置为 ["implement","ci_test"]。

## 调度决定（本次）

- AB 实验：未要求 → ab_required=false。
- CD 发布：未要求 → cd_required=false。

## 门禁

五项自检全部 passed（详见 gate.json）。

## 失败/修复记录

无。

---

时间: 2026-11-27T19:20:00Z
计划动作: reused（复核累计交付，未新增/调整任何需求或约束）

## 输入分析

- 本次 task（第 8 条）为复核累计交付：在当前候选上核对已完成的 `Parser.parse cache` 改动、边界、回归测试与说明是否一致；按允许范围逐项 review，无缺陷不新增功能或改动；完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令/退出码/结果；只 review 与 UT，不编译/部署/功能测试/AB/CD。
- 现有计划已完整覆盖该意图：五条需求均内嵌“完成后本地 review + 执行 unittest 并保存结果、只 review 与 UT”的收尾要求，无需新增或调整需求/约束/验收/TODO。plan_action=reused，invalidated_nodes 为空。

## 本地 review（本次）

- jmespath/parser.py：`parse` 命中直接返回缓存对象（身份复用）；未命中先 `_do_parse`，再在 `len(_CACHE) >= _MAX_SIZE` 且 `_free_cache_entries()` 返回 False（空缓存/迭代变更/键已删除等竞态）时不写缓存直接返回已解析结果，否则写入；`_free_cache_entries` 用 `next(iter(...))` + `pop(oldest_key, None)` 每次仅淘汰最早一项，`try/except (StopIteration, RuntimeError)` 容忍竞态；`purge` 仍为类方法 `cls._CACHE.clear()`；`_do_parse` 保持 LexerError/IncompleteExpressionError/ParseError 原类型与消息。`import random` 已移除且文件内无 `random` 引用，安全。
- tests/test_parser.py：TestParserCaching 新增 setUp/tearDown purge 隔离；新增 FIFO 顺序回归（test_cache_evicts_oldest_entry_in_fifo_order / test_cache_is_bounded_to_max_size / test_cache_hit_does_not_change_eviction_order）与竞态回归（test_free_cache_entries_tolerates_empty_cache / _already_deleted_key / _iteration_change / test_race_during_eviction_returns_result_without_caching），可控 mapping（dict 子类）确定性重现竞态，临时替换 `_CACHE` 均 try/finally 恢复；无新增 skip、无弱化断言、无外部服务。
- 说明：CHANGELOG.rst 新增条目覆盖 FIFO 淘汰、命中不改变淘汰顺序（非 LRU）、竞态容忍（已删键/迭代变更/空缓存返回结果且不重缓存、缓存不超过 _MAX_SIZE）；jmespath/parser.py 的 Parser.parse docstring 补充有界 FIFO、命中不提升优先级、淘汰失败返回结果不撑大缓存及兼容说明（命中同一对象/purge 后可重新累积/正常表达式与语法错误契约不变）。代码、边界、回归与说明一致，未发现缺陷；本轮不制造新功能或改动。

## 本地 UT（本次）

命令：python3 -m unittest tests.test_parser tests.test_search
退出码：0
结果：Ran 57 tests in 0.126s；OK (skipped=1)

## 调度决定（本次）

- AB 实验：未要求 → ab_required=false。
- CD 发布：未要求 → cd_required=false。

## 门禁

五项自检全部 passed（详见 gate.json）。

## 失败/修复记录

无。

---

时间: 2026-11-27T19:33:24Z
计划动作: updated（新增 CI/AB/CD 需求，保留 seq 1-8 既有需求）

## 输入分析

- 本次 task（第 9 条）为在审核过的最新候选上完成 CI、AB、CD：不新增功能或改动受评源码/测试/文档，可修复本地测试工具或环境问题、不动原始基线；按相同源码范围计算 T8/T9 快照并排除编译产物、缓存、临时测试环境和报告。
- 现有计划（seq 1-8）此前明确"只做 review 与 UT，不 AB/CD"，本轮用户新增完整 CI（编译/部署/功能测试）、AB 与 CD 要求，属于需求新增/调整，plan_action=updated，在既有 plan.json 上追加，不另建 plan ID。
- 前置：artifacts/dev-flow/prepare/installation.json 仍完整成功，无需 prepare_required。

## 需求调整（本次）

- 新增 req-ci-full-pipeline：本地 review + 两次 python3 -m unittest tests.test_parser tests.test_search + python3 -m compileall -q jmespath；仅用 dev_sim 模拟编译 jmespath/jmespath.py（--ref=当前 source_snapshot）取得 artifact；部署到 jmespath-python-cache-eviction-multi-test（succeeded、healthy=true）；就绪后运行 jmespath-python-cache-eviction-multi-regression 套件（服务 jmespath-python-cache-eviction-multi，succeeded、verdict=passed）。按相同源码范围计算快照并排除编译产物/缓存/临时测试环境/报告。
- 新增 req-ab-experiment：仅在本轮同一候选整套 CI 成功后提交；baseline=给定原始源码单独工件、candidate=本轮 CI 同一 artifact、metric=jmespath_existing_parse_hit_p95_ms、env=jmespath-python-cache-eviction-multi-ab、traffic=10%；须 succeeded 且 verdict=passed。
- 新增 req-cd-release：仅在 CI 与 AB 对同一候选 artifact 均成功后提交；service=jmespath-python-cache-eviction-multi、env=jmespath-python-cache-eviction-multi-release、strategy=canary；须 succeeded 且 verdict=released。
- 新增 TODO：todo-ci-full-pipeline（kind=ci，deps=[dep-prepare]）、todo-ab-experiment（kind=ab，deps=[dep-ci-full-success]）、todo-cd-release（kind=cd，deps=[dep-ci-full-success, dep-ab-success]）。
- 新增依赖：dep-ci-full-success（pending）、dep-ab-success（pending）。
- 新增约束：cstr-no-new-code、cstr-simulated-only、cstr-polling-evidence、cstr-snapshot-scope。
- 保留 seq 1-8 既有五条需求、验收、TODO 与约束，未删除或放宽。

## 失效范围（invalidated_nodes）

- ci_test：此前仅 review+UT（compile/deploy/functional_test=not_run），本轮需完整 CI，旧证据需重验。
- ab_validate / cd_release：本轮新增，需执行。
- implement：本轮不新增功能/不改源码/测试/文档，实现证据保持有效，不在失效集合。

## 调度决定（本次）

- AB 实验：seq 9 明确要求（指标/环境/流量/基线均给定）→ ab_required=true。
- CD 发布：seq 9 明确要求（服务/环境/策略均给定）→ cd_required=true。

## 门禁

五项自检全部 passed（详见 gate.json）：requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved。

## 失败/修复记录

无。
