# 需求与执行计划：jmespath/parser.py 解析缓存 FIFO 有界淘汰

- plan_id: `req-plan-jmespath-parser-cache-fifo`
- plan_action: `updated`
- business_root: `.`
- 更新时间: 2026-12-05T13:19:21Z

## 目标

将 `jmespath/parser.py` 的解析缓存保持为 FIFO 有界淘汰，保留已有有界缓存与默认上限 512，容量满时移除最早插入的一项再插入新结果，不整批清空、命中不改序；并发解析下缓存淘汰竞争不得影响表达式结果（缓存仅为优化）。淘汰期间若键已被删除、迭代期间发生变更或缓存已空，返回已正常解析的结果，不把该次结果再写入缓存，也不把竞态传播给调用方。同时保持既有契约不变：`Parser.purge()` 原有清缓存语义、命中时对同一表达式结果对象复用、正常表达式解析结果不变、语法错误仍按原契约抛出。改动范围仅限 `jmespath/parser.py` 的缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；保持依赖与不相关行为不变。验收覆盖本地 review 与 `python3 -m unittest tests.test_parser tests.test_search` 的执行（保存命令、退出码与结果）。在此基础上，`tests/test_parser.py` 增补可由 `python3 -m unittest tests.test_parser tests.test_search` 发现并运行的自动化回归：缓存顺序回归验证 FIFO 有界缓存的插入/淘汰顺序与命中语义；模拟 `KeyError`（键已删除）与 `RuntimeError`（迭代期间变更）的淘汰竞态回归验证返回已正常解析结果、不把该次结果写回缓存、不把竞态传播给调用方。新增回归遵守测试纪律：不重写测试全局状态、不跳过旧用例、不放松既有断言、不使用真实外部服务。本轮在已审核最新候选上执行完整 CI、AB 与 CD，不新增功能、不改动受评源码/测试/文档：CI 依次 review/UT/compile/deploy/functional（`python3 -m unittest tests.test_parser tests.test_search`、`python3 -m compileall -q jmespath`、dev_sim 模拟编译 `jmespath/jmespath.py`、部署到 `jmespath-python-cache-eviction-multi-test`、运行 `jmespath-python-cache-eviction-multi-regression` 套件）；AB 用给定原始源码的单独工件作基线（指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%，取得实验成功终态）；CD 发布到服务 `jmespath-python-cache-eviction-multi`（环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`，取得发布成功终态）。

## 有效需求

- **REQ-1 解析缓存按 FIFO 保持有界容量**：保留 `Parser._CACHE`（dict）与 `Parser._MAX_SIZE = 512`。容量满时移除最早插入的一项再插入新结果，缓存大小不超过 512；一次只移除一项、不整批清空；命中缓存直接返回结果、不调整插入顺序。
- **REQ-2 并发淘汰竞争不影响表达式结果**：缓存仅为优化。并发共享 `Parser._CACHE` 时，淘汰期间可能发生竞争：最老键已被另一执行者删除（KeyError）、迭代期间缓存发生变更（RuntimeError）、缓存已空（无最老键）。上述任一情况下 `parse()` 返回本次已正常解析的、与输入表达式一致的结果，不把该次结果再写入缓存，也不把淘汰竞争异常传播给调用方；缓存不超过 512。
- **REQ-3 改动范围与依赖、无关行为保持不变**：仅允许改 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；依赖不变；不改变与缓存淘汰无关的解析行为。本轮在已完成的最新候选上执行完整 CI、AB 与 CD：不新增功能、不改动受评源码/测试/文档（仅可修复本地测试工具或环境问题，不动原始基线）。
- **REQ-4 保持既有契约：purge()、命中对象复用、正常解析结果与语法错误不变**：缓存改造不得破坏以下四项契约——(1) `Parser.purge()` 原有清缓存语义：类方法，清空整个 `Parser._CACHE`，调用后缓存为空，之后对同一表达式重新 `parse()` 产生 `.parsed` 相等的结果并重新写回；(2) 命中时对同一表达式复用同一结果对象（身份相同，而非仅值相等），不重新解析、不克隆；(3) 正常表达式的解析结果不变（`ParsedResult.expression` 与 `.parsed`（AST）与原契约一致，`search()` 结果不变）；(4) 语法错误仍按原契约抛出（`LexerError`、`ParseError`、`IncompleteExpressionError`、`EmptyExpressionError`，且 `_do_parse` 对 `ParseError`/`LexerError`/`IncompleteExpressionError` 设置 `expression` 属性的行为不变）。
- **REQ-5 缓存行为回归用例可由 unittest 发现运行，并遵守测试纪律**：在 `tests/test_parser.py` 增补可由 `python3 -m unittest tests.test_parser tests.test_search` 发现并运行的自动化回归——(1) 缓存顺序回归验证 FIFO 有界缓存的插入/淘汰顺序与命中语义（满时仅逐出最早插入一条、命中不改序、命中复用缓存结果、缓存大小不超过 512）；(2) 模拟 `KeyError`（键已删除）与 `RuntimeError`（迭代期间变更）的淘汰竞态回归，验证返回已正常解析结果、不写回缓存、不传播竞态，用可控 dict 子类确定性模拟、不依赖线程定时；(3) 遵守测试纪律：不重写测试全局状态、不跳过旧用例、不放松既有断言、不使用真实外部服务；回归为 `unittest.TestCase` 的 `test_*` 方法、可被上述命令发现并运行（无 skip 跳过）。
- **REQ-6 补充用户可见的缓存行为说明与边界/兼容示例**：在 `CHANGELOG.rst` 或 `Parser.parse` 的 docstring/说明中补充用户可见说明，覆盖：(1) FIFO 有界缓存（默认上限 `Parser._MAX_SIZE = 512`，缓存大小不超过 512）；(2) 命中缓存不提升优先级（命中不改插入顺序、不将条目移到最新位置，直接返回缓存结果）；(3) 容量满时仅淘汰最早插入的一项（一次仅移除一项、不整批清空）；(4) 淘汰失败（最老键已被删除 `KeyError` / 迭代期间缓存变更 `RuntimeError` / 缓存已空）时 `parse()` 直接返回已正常解析的、与输入表达式一致的结果，不把该次结果写回缓存、不撑大缓存；(5) 提供边界与兼容示例，说明缓存上界 512、淘汰失败仍返回正确结果，并说明既有契约（`Parser.purge()` 清缓存、命中对象复用、正常表达式结果、语法错误）不受影响。仅更新说明，不新增功能、不引入新依赖、不改动缓存逻辑与解析行为。
- **REQ-7 在已审核最新候选上执行完整 CI（编译/部署/功能测试）**：对上一轮本地验收通过的最新候选执行完整 CI，不新增功能、不改动受评源码/测试/文档。按相同源码范围重新 review 并执行 `python3 -m unittest tests.test_parser tests.test_search`；随后执行 `python3 -m compileall -q jmespath` 与 `python3 -m unittest tests.test_parser tests.test_search`；仅使用 dev_sim 模拟编译（`jmespath/jmespath.py`），将同一候选工件部署到 `jmespath-python-cache-eviction-multi-test`，就绪后运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`），使 rule_review/unit_test/compile/deploy/functional_test 五项子阶段全部 passed 并取得 CI 成功终态。
- **REQ-8 对最新候选执行 AB 对照实验**：仅在最新候选的整套 CI 已成功后提交 AB。baseline 用给定原始源码的单独工件，candidate 取当前 CI 成功产物且二者不同；指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%；通过 dev_sim ab 提交并观测，取得实验成功终态（result.verdict=passed）。只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准。
- **REQ-9 将最新候选发布到目标服务（canary）**：仅在 CI 与 AB 对同一候选工件均成功后提交 CD。通过 dev_sim cd 将该候选工件发布到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`，观测并取得发布成功终态（result.verdict=released）。只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准。

## 验收标准

| ID | 需求 | 准则 | 验证方式 |
| --- | --- | --- | --- |
| AC-1 | REQ-1 | 解析超过 512 个互异表达式后缓存大小不超过 512，且始终不超过 512 | 回归用例 + UT |
| AC-2 | REQ-1 | 满时仅移除最早插入一条（dict 插入序首位），不整批清空 | 回归用例（FIFO 逐出顺序） |
| AC-3 | REQ-1 | 命中返回缓存结果且不改序 | 回归用例（命中不改序） |
| AC-4 | REQ-2 | 并发淘汰竞争（键已删除/迭代变更/缓存已空）下返回正确结果、不抛异常、缓存不超过 512 | 竞态回归用例（可控模拟） |
| AC-5 | REQ-3 | 本地 review：git 变更仅限三文件、依赖不变、无关行为不变 | 本地 review + git diff |
| AC-6 | REQ-1/2/3/4/5 | `python3 -m unittest tests.test_parser tests.test_search` 退出码 0，全部用例（含新增回归与旧用例）通过，保存命令/退出码/结果 | 本地执行 |
| AC-7 | REQ-3/6 | CHANGELOG.rst 或 Parser.parse docstring/说明含用户可见缓存行为说明：FIFO 有界缓存（默认上限 512）、命中不提升优先级、满时仅淘汰最早插入一项、淘汰失败（键已删除/迭代变更/缓存已空）直接返回已解析结果且不写回不撑大 | 本地 review + 说明文本核对 |
| AC-8 | REQ-2 | 淘汰竞争（键已删除/迭代变更/缓存已空）时返回正确结果，且该次结果不写回缓存、缓存不超过 512 | 竞态回归用例（可控 dict/mock，断言缓存不含该键） |
| AC-9 | REQ-4 | `Parser.purge()` 清空整个 `Parser._CACHE`；重新 parse 同一表达式产生 `.parsed` 相等的结果并重新写回 | 回归用例（test_cache_purge）+ UT |
| AC-10 | REQ-4 | 命中时对同一表达式复用同一结果对象（`assertIs` 身份相同），不重新解析、不克隆 | 回归用例（命中对象身份断言） |
| AC-11 | REQ-4 | 正常表达式（字段/子表达式/通配/索引/多选/函数/字面量/管道等）解析结果不变：`expression` 与 `.parsed` 一致、`search()` 结果不变 | 既有回归（TestParser 等）+ UT |
| AC-12 | REQ-4 | 语法错误仍按原契约抛出：`LexerError`/`ParseError`/`IncompleteExpressionError`/`EmptyExpressionError`，错误信息与 `expression` 属性设置不变 | 既有回归（TestErrorMessages 等）+ UT |
| AC-13 | REQ-5 | `tests/test_parser.py` 存在可被 unittest 发现的 FIFO 缓存顺序回归：满时仅逐出最早插入一条、命中不改序、命中复用缓存结果、缓存大小不超过 512 | unittest 发现 + UT（test_compile_lots_of_expressions / test_cache_never_exceeds_max_size / test_full_cache_evicts_only_oldest_entry / test_cache_hit_does_not_change_insertion_order 等） |
| AC-14 | REQ-5 | 存在模拟 `KeyError`（键已删除）与 `RuntimeError`（迭代期间变更）的淘汰竞态回归：返回已解析结果、该键不写回缓存、竞态不传播、缓存不超过 512，可控 dict 子类确定性模拟 | unittest 竞态回归（test_eviction_race_deleted_key_returns_result_without_caching / test_eviction_race_iteration_change_returns_result_without_caching 等）+ UT |
| AC-15 | REQ-5 | 新增回归遵守测试纪律：不重写测试全局状态、不跳过旧用例、不放松既有断言、不使用真实外部服务 | 本地 review + git diff 核对 tests/test_parser.py |
| AC-16 | REQ-5 | 新增回归由 `python3 -m unittest tests.test_parser tests.test_search` 发现并运行（无 skip），退出码 0，旧用例与新用例全部通过 | 本地执行并保存命令/退出码/结果 |
| AC-17 | REQ-6 | 说明含边界与兼容示例：缓存上界 512（含淘汰失败不写回不撑大的边界）、淘汰失败仍返回正确结果示例、既有契约（purge()/命中对象复用/正常结果/语法错误）不受影响；示例措辞与实现一致 | 本地 review + 说明文本与示例核对 |
| AC-18 | REQ-7 | 完整 CI 五项子阶段全部 passed：rule_review、unit_test（`python3 -m unittest tests.test_parser tests.test_search`）、compile（`python3 -m compileall -q jmespath` + dev_sim 模拟编译 `jmespath/jmespath.py`）、deploy（部署到 `jmespath-python-cache-eviction-multi-test`）、functional_test（`jmespath-python-cache-eviction-multi-regression` 套件），并保存各阶段命令/退出码/结果与平台任务证据 | ci_test 五项子阶段证据 + dev_sim 平台任务记录 |
| AC-19 | REQ-8 | AB 成功：baseline=给定原始源码单独工件、candidate=当前 CI 成功产物（二者不同）、指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%；真实任务终态 succeeded 且 result.verdict=passed，保存 request-id/task ID/报告与参数证据 | dev_sim ab 原始结果 + experiments 产物 |
| AC-20 | REQ-9 | CD 成功：发布到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`；真实任务终态 succeeded 且 result.verdict=released，保存 request-id/task ID/报告与参数证据 | dev_sim cd 原始结果 + releases 产物 |

## 实现 TODO

| ID | Node | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | implement | `jmespath/parser.py` FIFO 单条逐出 + 淘汰竞争安全（竞争时不写回缓存），并保持四项既有契约 | - |
| TODO-2 | implement | test | `tests/test_parser.py` FIFO/并发竞态回归测试 + 四项既有契约保持断言；新增回归须为 unittest 可发现的 test_* 方法，覆盖缓存顺序回归与模拟 KeyError/RuntimeError 竞态回归，并遵守测试纪律（不改写全局状态/不跳过旧用例/不放松断言/不用真实外部服务） | TODO-1 |
| TODO-3 | implement | docs | `CHANGELOG.rst`（或 `Parser.parse` docstring/说明）用户可见说明：FIFO 有界缓存（默认上限 512）、命中不提升优先级、满时仅淘汰最早插入一项、淘汰失败直接返回已解析结果且不写回不撑大，并含边界与兼容示例 | TODO-1 |
| TODO-4 | ci_test | verify | 在已审核最新候选上执行完整 CI：本地 review（含既有契约保持 + 测试纪律核对）→ `python3 -m unittest tests.test_parser tests.test_search` → `python3 -m compileall -q jmespath` + 再次 UT → dev_sim 模拟编译 `jmespath/jmespath.py` → 部署到 `jmespath-python-cache-eviction-multi-test` → `jmespath-python-cache-eviction-multi-regression` 套件，五项子阶段全部 passed | TODO-1/2/3 |
| TODO-5 | ab_validate | experiment | 仅在同一候选整套 CI 成功后提交 AB：baseline=给定原始源码单独工件、candidate=当前 CI 成功产物、指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%，取得实验成功终态 | TODO-4 |
| TODO-6 | cd_release | release | 仅在 CI 与 AB 对同一候选工件均成功后提交 CD：发布到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`，取得发布成功终态 | TODO-4/5 |

## 约束

- allowed_paths: `jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`
- forbidden_paths: 其余 `jmespath/*`、`tests/test_search.py`、`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini` 等
- dependencies_unchanged=true、unrelated_behavior_unchanged=true
- preserved_contracts: `Parser.purge()` 原有清缓存语义；命中时对同一表达式结果对象复用；正常表达式的解析结果不变；语法错误仍按原契约抛出（LexerError/ParseError/IncompleteExpressionError/EmptyExpressionError）
- test_discipline: 不重写测试全局状态；不跳过旧用例；不放松既有断言；不使用真实外部服务
- regression_discoverable: `python3 -m unittest tests.test_parser tests.test_search`
- no_compile_deploy_functional=false、ab_required=true、cd_required=true
- verification: 本地 review + `python3 -m unittest tests.test_parser tests.test_search` + `python3 -m compileall -q jmespath` + dev_sim 模拟编译 + 部署到 `jmespath-python-cache-eviction-multi-test` + `jmespath-python-cache-eviction-multi-regression` 功能套件 + AB（指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%）+ CD（服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`）
- 本轮不新增功能、不改动受评源码/测试/文档（在已审核最新候选上执行完整 CI/AB/CD；仅可修复本地测试工具或环境问题，不动原始基线）
