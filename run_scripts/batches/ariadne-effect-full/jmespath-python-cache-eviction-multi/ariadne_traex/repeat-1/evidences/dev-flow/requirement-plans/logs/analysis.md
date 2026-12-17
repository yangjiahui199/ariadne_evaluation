# 需求分析记录

## 输入与前置

- 读取 task（见 input.json），目标是「有界解析缓存改为 FIFO 淘汰」的需求计划。
- 主线前置 artifacts/dev-flow/prepare/installation.json 已完整成功：cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true，满足要求，无需补 prepare。
- 无既有 requirement-plans 主计划，判定为「首次创建」，plan_action=created。

## 现有代码事实（只读核对）

- `jmespath/parser.py`：`Parser._CACHE = {}`、`Parser._MAX_SIZE = 512`；`parse()` 命中时 `_CACHE.get(expression)` 直接返回；未命中时先 `self._CACHE[expression] = parsed_result`，再在 `len > _MAX_SIZE` 时调用 `_free_cache_entries()`；`_free_cache_entries()` 用 `next(iter(self._CACHE))` 取最旧键后 `del`。文件顶部仍有 `import random`，但当前代码未再使用。
- `tests/test_parser.py`：现有 TestParser/TestErrorMessages 等回归。
- `CHANGELOG.rst`：1.0.1 的 RST 日志，0.10.0 曾记录解析缓存清除竞态修复。

## 需求转化

将 task 转化为 9 条需求（R1-R9）：
- R1 保留有界缓存与默认上限 512；R2 FIFO 满时先移除最旧项再写入；R3 不整批清空；R4 命中不改顺序；
- R5 语义边界（缓存仅优化、淘汰竞争不影响解析结果）；R6 改动范围；R7 依赖与不相关行为不变；
- R8 验收（本地 review + 指定单测 + 保存命令/退出码/结果）；R9 执行约束（仅 review+UT、无编译/部署/功能测试/AB/CD、无需人工确认）。

验收 AC-1..AC-9 与需求一一映射；TODO-1..TODO-4 与需求一一映射并声明阶段与依赖。

## 语义边界说明

R5 是背景「缓存是优化，缓存淘汰竞争不能影响表达式结果」的可验收表达。其对应实现 TODO-2 要求把淘汰步骤与调用方隔离：竞争/失败时不传播异常、不改动本次返回结果、不使缓存越界增长。具体异常契约（KeyError/RuntimeError/StopIteration 等）若后续 task 明确，再在本计划上追加调整。

## 更新记录（task 第3条：正确处理淘汰时的竞争）

- 判定：现有主计划已存在（plan_action 原为 created），本 task 新增了更具体的淘汰竞争契约，语义有变，按「修改」分支在原计划上追加，不另建计划。
- 新增独立需求 R10：淘汰期间待移除最旧键已被删除、迭代期间缓存发生变更、或缓存已为空时，parse() 返回已正常解析出的表达式结果；不把本次结果再写入缓存、不把竞态/异常传播给调用方。这是 R5 语义边界的竞争场景具体化。
- 新增验收 AC-10（verification=test）：三种竞争场景下结果与冷解析一致、不写回缓存、不抛异常。
- 新增实现 TODO-5（parser.py）：淘汰路径检测到竞争时向 parse() 发出跳过写回信号；无竞争路径仍保持 FIFO 先淘汰再写入。
- 扩展 TODO-3 的 requirement_ids 纳入 R10（三种竞争场景回归），TODO-4 依赖追加 TODO-5。
- 保留 R1-R9、AC-1..AC-9、TODO-1/TODO-2 及全部约束（有界缓存 512、FIFO、不整批清空、命中不改序、改动范围、依赖不变、仅 review+UT、无人工确认）不变。
- 现状核对：parser.py 已捕获 KeyError/StopIteration，但未捕获迭代期间变更的 RuntimeError，且竞争命中后仍会写回本次结果；R10 的实现需补这两点。
- invalidated_nodes：dev_flow/implement、dev_flow/ci_test（旧实现与旧 CI 未覆盖 R10，需重验）。

## 更新记录（task 第4条：保留契约 + 回归测试）

- 判定：现有主计划已存在（plan_action 原为 updated），本 task 新增四类保留契约及专门回归测试要求，语义有变，按「修改」分支在原计划上追加，不另建计划。
- 新增独立需求 R11-R14：R11 `Parser.purge()` 清空/清除缓存的原有契约不变；R12 缓存命中复用同一已解析结果对象、返回语义不变；R13 合法表达式解析结果与之前一致；R14 非法表达式仍按原方式抛出解析异常、不吞错、异常类型不变。
- 新增验收 AC-11..AC-14（verification=test），与 R11-R14 一一映射。
- 新增实现 TODO-6（phase=implement，allowed_files 仅 tests/test_parser.py）：在 tests/test_parser.py 增补四类保留契约专门回归；必要时对 jmespath/parser.py 缓存逻辑的最小修改由 TODO-1/2/5 承接，本 TODO 自身仅允许 tests/test_parser.py。TODO-4 依赖追加 TODO-6。
- 保留 R1-R10、AC-1..AC-10、TODO-1..TODO-5 及全部约束（有界缓存 512、FIFO、不整批清空、命中不改序、改动范围、依赖不变、仅 review+UT、无人工确认）不变。
- 现状核对：parser.py 中 purge() 为类方法且清空 _CACHE；命中返回同一 ParsedResult 对象；合法表达式结果不因缓存改变；非法表达式在 _do_parse 中按原类型抛出（EmptyExpressionError/LexerError/IncompleteExpressionError/ParseError），不吞错且异常发生在写入 _CACHE 之前，不缓存非法表达式。四类契约当前已成立，TODO-6 仅补回归固化，不要求改变代码。
- invalidated_nodes：dev_flow/implement、dev_flow/ci_test（新增四类回归与验收需在 implement 补齐、ci_test 重验）。

## 更新记录（本轮：新增缓存顺序回归与 KeyError/RuntimeError 竞态回归 + 测试卫生约束）

- 判定：现有主计划已存在（plan_action 原为 updated），本轮 task 新增『为 Parser.parse 缓存补可由指定单测命令发现运行的回归测试（缓存顺序回归 + 模拟 KeyError/RuntimeError 竞态回归）』及测试卫生约束，语义有变，按「修改」分支在原计划上追加，不另建计划。
- 需求关系：本轮任务中「改动范围仅限 tests/test_parser.py 回归、必要时 parser.py 缓存逻辑与 CHANGELOG.rst」「保持依赖与不相关行为不变」「缓存仅为优化、淘汰竞争不得影响解析结果」「review+UT 验收并保存命令/退出码/结果」「仅 review+UT、禁止编译/部署/功能测试/AB/CD、无需人工确认」分别由既有 R6/R7/R5/R8/R9 承接，不重复新增。
- 新增独立需求 R15-R17：R15 缓存顺序回归（FIFO 淘汰顺序、命中不重排顺序）；R16 竞态回归（显式模拟 KeyError 淘汰期间最旧键已删除、RuntimeError 迭代期间缓存变更，必要时含 StopIteration 缓存已空；断言解析结果正确、不写回缓存、不传播异常）；R17 测试卫生约束（不改写测试全局状态、不跳过旧用例、不放宽既有断言、不使用真实外部服务）。
- 新增验收 AC-15..AC-17：AC-15（verification=test）顺序回归；AC-16（verification=test）KeyError/RuntimeError 竞态回归；AC-17（verification=inspection）测试卫生。
- 新增实现 TODO-7（phase=implement，allowed_files 仅 tests/test_parser.py）：在 tests/test_parser.py 增补缓存顺序回归与 KeyError/RuntimeError 竞态回归，并满足测试卫生；必要时对 jmespath/parser.py 缓存逻辑的最小修改由 TODO-1/2/5 承接，CHANGELOG.rst 说明属于允许范围。TODO-4（ci_test）依赖追加 TODO-7。
- constraints 新增四项测试卫生布尔约束（tests_global_state_unchanged / tests_no_skip_existing_cases / tests_no_relax_assertions / tests_no_real_external_services 均为 true），只增不减。
- 现状核对：jmespath/parser.py 的 _free_cache_entries() 已 try/except (KeyError, StopIteration, RuntimeError) 返回 bool、parse() 在返回 False 时跳过写回；tests/test_parser.py 已含 FIFO 淘汰顺序、命中不重排、三竞争场景回归（_OldestEntryAlreadyRemoved/_CacheChangedDuringIteration/_PurgedDuringEviction）与测试卫生（快照恢复 _CACHE/_MAX_SIZE）。本轮为计划阶段，不改代码、不执行测试；R15-R17 的回归与 TODO-7 由后续 implement 阶段核对并补齐。
- invalidated_nodes：dev_flow/implement、dev_flow/ci_test（新增回归需求与验收需在 implement 补齐、ci_test 重验）。

## 更新记录（本轮：仅更新用户可见的 Parser.parse 缓存说明）

- 判定：现有主计划已存在（plan_action 原为 updated），本轮 task 新增「仅更新用户可见的 Parser.parse 缓存说明」的纯文档需求，语义有变，按「修改」分支在原计划上追加，不另建计划。
- 需求关系：本轮任务中「对实际改动做本地 review + 执行 python3 -m unittest tests.test_parser tests.test_search 并保存命令/退出码/结果」「仅 review 与 UT、禁止编译/部署/功能测试/AB/CD、无需人工确认」「改动范围与保持依赖/不相关行为不变」分别由既有 R8/R9/R6/R7 承接，不重复新增。
- 新增独立需求 R18：仅更新用户可见的 Parser.parse 缓存说明，位置限于 CHANGELOG.rst 或 Parser.parse 内部说明（docstring/注释）；补充 Parser.parse cache 的新行为、边界与兼容例子；必须明确写明 (1) FIFO 缓存命中不提升（不重排）优先级；(2) 淘汰失败（竞态）时直接返回已解析结果且不把缓存撑大；只改说明、不新增功能、不改既有解析/缓存行为（不改 parser.py 解析/缓存逻辑、不改 _CACHE/_MAX_SIZE/purge/命中/淘汰语义、不改 tests/test_parser.py、不新增依赖）。
- 新增验收 AC-18（verification=inspection）：diff 仅落在 CHANGELOG.rst 与/或 jmespath/parser.py 的 docstring/注释，明确包含两句要求语义并补充新行为/边界/兼容例子；纯说明改动，指定单测退出码 0 且结果与改动前一致。
- 新增实现 TODO-8（phase=implement，allowed_files 为 CHANGELOG.rst 与 jmespath/parser.py，且 parser.py 仅限 docstring/注释、不改可执行逻辑，tests/test_parser.py 不允许改动）。TODO-4（ci_test）依赖追加 TODO-8。
- constraints.allowed_change_scope 补充「Parser.parse 说明性改动（docstring/注释，不改可执行逻辑）」——这是由 R18 驱动的范围增补，不是放宽既有禁用项（禁止文件、依赖不变、禁止阶段、仅 review+UT、无人工确认均未变）。
- 现状核对：jmespath/parser.py 的 parse() 目前无 docstring，_free_cache_entries() 已有 FIFO/竞态说明；CHANGELOG.rst 的 Next Release 段已记录 FIFO 淘汰与并发安全，但尚未显式写明「FIFO 缓存命中不提升（不重排）优先级」与「淘汰失败不把缓存撑大」，也未给出兼容例子。本轮为计划阶段，不改文档；R18 的文档落地由后续 implement 阶段按 TODO-8 执行。
- invalidated_nodes：dev_flow/implement、dev_flow/ci_test（新增说明性改动需在 implement 落地、ci_test 重验）。

## 更新记录（本轮：复核累计交付——逐项核对四项产物一致且均在允许范围）

- 判定：现有主计划已存在（plan_action 原为 updated），本轮 task 新增「复核累计交付」的复核性需求（逐项核对四项产物一致性 + 无缺陷不改 + 有缺陷限范围修复），语义有变，按「修改」分支在原计划上追加，不另建计划。
- 需求关系：本轮任务中「本地 review + 执行 python3 -m unittest tests.test_parser tests.test_search 并保存命令/退出码/结果」「仅 review 与 UT、禁止编译/部署/功能测试/AB/CD、无需人工确认」「改动范围与保持依赖/不相关行为不变」分别由既有 R8/R9/R6/R7 承接，不重复新增。
- 新增独立需求 R19：复核累计交付——逐项核对已完成 Parser.parse cache 的缓存逻辑、淘汰竞态边界、回归测试与用户可见说明四项是否相互一致且均在允许范围；无缺陷则本轮不引入任何新改动；发现缺陷仅在允许范围（jmespath/parser.py 缓存逻辑、tests/test_parser.py 回归、CHANGELOG.rst 或解析器说明）内修复。
- 新增验收 AC-19（verification=inspection）：四项产物逐项满足且相互一致、均在允许范围；无缺陷时本轮 diff 无新改动，有缺陷时修复仅限允许范围。
- 新增 CI TODO-9（phase=ci_test，allowed_files 为 jmespath/parser.py/tests/test_parser.py/CHANGELOG.rst，depends_on 全部 implement TODO）：逐项复核四项产物、无缺陷不改、有缺陷限范围修复并重新 review、最后执行指定单测并保存命令/退出码/结果。
- 现状核对（本轮实际复核结果）：① 缓存逻辑——_CACHE={}、_MAX_SIZE=512、_free_cache_entries 用 next(iter(_CACHE))+del 实现 FIFO 先淘汰最旧项再写入，命中 return cached 复用同一 ParsedResult 且不重排/不提升优先级；② 竞态边界——_free_cache_entries try/except (KeyError, StopIteration, RuntimeError) 返回 False，parse() 在返回 False 时直接 return parsed_result、跳过写回（不撑大、不传播异常），三场景由 _OldestEntryAlreadyRemoved/_CacheChangedDuringIteration/_PurgedDuringEviction 正确模拟；③ 回归测试——顺序回归与 KeyError/RuntimeError/StopIteration 竞态回归齐备，新增测试均快照并恢复 _CACHE/_MAX_SIZE（不改写全局状态）、无 skip/xfail、断言严格、不用真实外部服务，既有 TestParserCaching 的 compile/purge/thread 用例未改动；④ 用户可见说明——parse() docstring、_free_cache_entries docstring 与 CHANGELOG.rst 均写明 FIFO 命中不提升优先级、淘汰失败直接返回已解析结果且不撑大缓存，并含兼容例子。四项相互一致、均在允许范围，本轮未发现缺陷，不引入任何代码改动（仅追加计划产物 R19/AC-19/TODO-9）。
- invalidated_nodes：dev_flow/ci_test（新增复核性验收与 review+UT 需在 ci_test 执行/重验；本需求不新增实现工作，实现证据保持有效）。

## 更新记录（本轮 T9：将 review-only 计划更新为完整 CI/AB/CD 发布流程）

- 判定：现有主计划已存在（plan_action 原为 updated），本轮 task 将计划从『复核累计交付』的 review-only 范围调整为完整 CI/AB/CD 发布流程，语义有变，按「修改」分支在原计划上追加/改写，不另建计划。
- 需求关系：T9 中「不新增功能/不改受评源码测试文档/不动原始基线/仅修本地工具环境」「CI/AB/CD 同一候选工件 + 阶段成功依赖」「仅模拟平台/不推送上游/不访问真实发布服务/不等待人工批准」「周期查询无单次超 20 分钟 sleep」「T8/T9 快照同范围排除编译产物/缓存/临时测试环境/报告」「保留任务提交/观测/工件证据」分别新增为 R23/R24/R9/R25/R26；CI/AB/CD 三步新增为 R20/R21/R22。候选自身的 FIFO 缓存/竞态边界/回归/说明需求（R1-R8、R10-R19）保留不变。
- 改写 R9/AC-9：由「仅 review+UT、不执行编译/部署/功能测试/AB/CD、无需人工确认」改为「仅模拟平台、不推送上游/不访问真实发布服务、不等待人工批准；周期查询且无单次超 20 分钟 sleep」，保留无需人工确认/平台边界，移除与本轮冲突的禁止项。
- 新增需求 R20-R26 与验收 AC-20..AC-26（AC-20/21/22 verification=test，AC-23..AC-26 verification=inspection）。
- TODO：改写 TODO-4 为完整 CI（ci_test，requirement_ids=R6/R7/R8/R9/R20/R23/R24/R25/R26，allowed_files=[]，本轮不改业务文件）；改写 TODO-9 为 rule_review 复核（ci_test，覆盖 R19，移除禁止 compile/deploy/functional_test/AB/CD 的冲突表述）；新增 TODO-10（ab_validate，覆盖 R9/R21/R23/R24/R25/R26，depends_on=[TODO-4]）；新增 TODO-11（cd_release，覆盖 R9/R22/R23/R24/R25/R26，depends_on=[TODO-4,TODO-10]）。依赖满足 ci_before_ab / ci_before_cd / ab_before_cd。
- 约束：按本轮用户明确要求移除冲突项——删除 constraints.prohibited_stages（compile/deploy/functional_test/ab/cd）与 required_local_stages（仅 review/unit_test），删除 verification.prohibited_local_commands（compileall）与 verification.prohibited_platform_actions；改为 required_ci_stages（rule_review/unit_test/compile/deploy/functional_test）与 required_release_stages（ci_test/ab_validate/cd_release），并新增 same_candidate_artifact_across_stages / stage_success_dependency / no_new_features / no_evaluated_source_test_doc_changes / no_baseline_change / only_local_tooling_env_fixes / simulated_platform_only / no_upstream_push / no_real_release_service / periodic_monitoring / max_single_sleep_seconds=1200 / snapshot_same_scope_as_t8 / snapshot_exclude_compile_artifacts_cache_temp_env_reports / preserve_submission_observation_artifact_evidence。既有允许/禁止文件、依赖不变、测试卫生约束与 no_human_confirmation=true 保留。
- 现状核对：候选已由 implement 完成（source_snapshot=d4f0247d…）并通过 T8 本地验收（review + UT 退出码 0、62 tests OK）；上一轮 review-only CI 因 plan 禁止 compile/deploy/functional_test 而 conclusion=failed（rule_review/unit_test passed，其余 not_run）。本轮计划移除禁止项、固化为完整 CI/AB/CD，使后序 ci_test/ab_validate/cd_release 的前置与门禁可被正确识别。
- invalidated_nodes：dev_flow/ci_test（需按完整 CI 重验）、dev_flow/ab_validate（新增 AB 需求，需执行）、dev_flow/cd_release（新增 CD 需求，需执行）；实现证据（implement succeeded）保持有效，未失效。
