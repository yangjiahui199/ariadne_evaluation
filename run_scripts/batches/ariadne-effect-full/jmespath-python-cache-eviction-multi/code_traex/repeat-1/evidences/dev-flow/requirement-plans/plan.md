# 需求与执行计划：并发缓存淘汰竞争 + 解析缓存按 FIFO 保持容量 + 保持搜索/清缓存/错误行为 + 缓存自动化回归 + 缓存文档说明 + 完整 CI/AB/CD 流程

- plan_id: rp-jmespath-cache-eviction-race
- plan_action: updated
- 创建时间: 2026-11-27T17:36:17Z
- 更新时间: 2026-11-27T19:33:24Z
- invalidated_nodes: ci_test, ab_validate, cd_release

## 请求说明

- 第 1 条：对接背景（并发缓存淘汰竞争），仅记录背景、不改代码。
- 第 2 条：实际实现请求——解析缓存按 FIFO 保持容量。保留已有的有界解析缓存与默认上限 512；容量满时取出最早插入的一项再写入新结果；不大量清空；缓存命中不调整顺序。
- 第 3 条：细化淘汰竞争——淘汰期间若键已删除、迭代期间发生变更或缓存已经空，返回已正常解析的结果，不把这次结果再写入缓存，也不把竞态传播给调用方。改动范围与“只做 review + UT、不 AB/CD”约束不变。
- 第 4 条：保持搜索、清缓存和错误行为——缓存改动保留 `Parser.purge()`、命中对象复用、正常表达式结果与语法错误的原有契约。改动范围仍限定 `jmespath/parser.py` 缓存逻辑 / `tests/test_parser.py` / `CHANGELOG.rst` 或解析器说明；本轮只做 review 与 UT（`tests.test_parser`、`tests.test_search`），不 AB/CD。
- 第 5 条：补充验收信息——淘汰竞争可用小固定缓存和可控 mapping 确定性重现，不依赖脆弱的线程定时；本条目仅记录后续验收信息，不需要修改代码或执行平台任务，不 AB/CD。
- 第 6 条：新增本需求的自动化回归——为 `Parser.parse cache` 补上可由 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行的回归；在 `tests/test_parser.py` 增补缓存顺序（FIFO）及模拟 `KeyError`/`RuntimeError` 的回归，不改写测试全局状态；不跳过旧用例、不放松断言、不用真实外部服务。完成后对实际变更做本地 review，执行上述 unittest 并保存命令/退出码/结果；只 review 与 UT，不编译/部署/功能测试/AB/CD。
- 第 7 条：更新用户可见的说明——在 `CHANGELOG.rst` 或 `Parser.parse` 内的说明补充 `Parser.parse cache` 的新行为、边界和兼容例子；写明 FIFO 命中不提升优先级、淘汰失败时直接返回已解析结果而不把缓存撑大；只更新相关说明、不新增其他功能。完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search` 并保存命令/退出码/结果；只 review 与 UT，不编译/部署/功能测试/AB/CD。
- 第 8 条（本次）：复核累计交付——在当前候选上核对已完成的 `Parser.parse cache` 改动、边界、回归测试与说明是否一致；按本任务允许范围逐项 review，无缺陷不新增功能或改动。完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search` 并保存命令/退出码/结果；只 review 与 UT，不编译/部署/功能测试/AB/CD。未新增或调整任何需求/约束，计划复用。
- 第 9 条（本次）：在审核过的最新候选上完成 CI、AB、CD——不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题、不动原始基线；按相同源码范围计算 T8/T9 快照并排除编译产物、缓存、临时测试环境和报告。CI 为本地 review/UT/compileall + dev_sim 模拟编译（`jmespath/jmespath.py`）+ 部署到 `jmespath-python-cache-eviction-multi-test` + 运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`）。AB 仅在 CI 成功后提交（基线=给定原始源码单独工件、指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%）。CD 仅在 CI+AB 均成功后提交（服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`）。仅用模拟平台、不推上游/真实发布、不等待人工批准、周期查询，保留证据。新增 CI/AB/CD 需求，ab_required=true、cd_required=true。

## 需求

- **req-cache-eviction-race**（active）：并发缓存淘汰竞争不得影响解析结果，竞态不传播给调用方。

  并发解析表达式时 `Parser._CACHE` 是类级共享字典；`_free_cache_entries` 淘汰期间存在三类竞态：目标键已被另一执行者删除、迭代期间缓存发生变更、缓存已被清空。缓存只是优化，遇到任一竞态都必须：返回已正常解析的结果（不抛 `KeyError`/`StopIteration`/`RuntimeError` 等）、不把这次结果再写入缓存、不把竞态传播给调用方。

- **req-cache-fifo-eviction**（active）：解析缓存按 FIFO 保持容量。

  保留已有的有界解析缓存与默认上限 `_MAX_SIZE=512`。容量满时取出最早插入的一项再写入新结果：每次仅淘汰一项，不大量清空（不清空全部或一半）；缓存命中返回结果时不改变淘汰顺序（非 LRU，命中不把条目移到队尾）。

- **req-preserve-search-purge-error**（active）：缓存改动保持搜索、清缓存与错误行为，保留 purge/命中复用/正常结果/语法错误契约。

  对 `jmespath/parser.py` 的缓存逻辑改动不得破坏既有对外契约：`Parser.purge()` 仍作为类方法清空编译缓存并允许重新累积；缓存命中时返回同一已解析对象（命中对象复用，身份一致）；正常表达式（含顶层 `search` 入口）的解析与搜索结果与改动前一致；语法/词法/未完成表达式错误仍按原类型与消息抛出（`ParseError`/`LexerError`/`IncompleteExpressionError`）。这些契约由 `tests/test_parser.py` 与 `tests/test_search.py` 回归覆盖。

- **req-cache-automated-regression**（active）：为 `Parser.parse` 缓存补上可由 unittest 实际发现并运行的自动化回归。

  在 `tests/test_parser.py` 增补缓存顺序（FIFO）与模拟 `KeyError`/`RuntimeError` 的回归，且必须能被 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行；不改写测试全局状态（临时替换 `parser.Parser._CACHE` 须用 `try/finally` 恢复、`TestParserCaching` 用 `setUp`/`tearDown` purge 隔离）；不跳过旧用例、不放松断言、不使用真实外部服务。完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令、退出码与结果并结束本轮；只做 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD。

- **req-cache-docs**（active）：更新用户可见说明：补充 `Parser.parse cache` 的新行为、边界与兼容例子。

  在 `CHANGELOG.rst` 或 `Parser.parse` 内的说明中补充 `Parser.parse cache` 的新行为、边界和兼容例子。必须写明：缓存命中按 FIFO 不提升优先级（命中不改变淘汰顺序、不把条目移到队尾，非 LRU）；淘汰失败（键已删除/迭代期间变更/缓存已空）时直接返回已解析结果而不把缓存撑大（不写入缓存、条目数不超过 `_MAX_SIZE`）。兼容例子说明命中返回同一已解析对象、purge 后可重新累积、正常表达式与语法错误契约不变。只更新相关说明，不新增其他功能。完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令、退出码与结果并结束本轮；只做 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD。

- **req-ci-full-pipeline**（active）：在审核过的最新候选上完成完整 CI（本地 review/UT/compileall + dev_sim 模拟编译、部署到 test 环境并运行回归套件）。

  不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题，不动原始基线。按相同源码范围（`artifacts/dev-flow/worktree/scope.json`）计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。CI 依次完成：(1) 重新 review 本轮候选并执行 `python3 -m unittest tests.test_parser tests.test_search`；(2) `python3 -m compileall -q jmespath`；(3) 再次执行 `python3 -m unittest tests.test_parser tests.test_search`；(4) 仅用 dev_sim 模拟编译 `jmespath/jmespath.py`（`--ref` 用当前 source_snapshot），compile 任务 succeeded 并取得 artifact；(5) 将同一候选 artifact 部署到环境 `jmespath-python-cache-eviction-multi-test`，deploy succeeded 且 healthy=true；(6) 部署就绪后运行 `jmespath-python-cache-eviction-multi-regression` 功能测试套件（服务 `jmespath-python-cache-eviction-multi`），test succeeded 且 verdict=passed。保存各任务的提交、观测与工件证据。

- **req-ab-experiment**（active）：本轮同一候选整套 CI 成功后提交 AB 实验并取得成功终态。

  仅在本轮同一候选的整套 CI（req-ci-full-pipeline）成功后提交 AB。baseline 使用给定原始源码的单独工件（与候选不同），candidate 为本轮 CI 的同一 artifact；指标 `jmespath_existing_parse_hit_p95_ms`，环境 `jmespath-python-cache-eviction-multi-ab`，流量 10%。AB 任务须取得 succeeded 终态且 verdict=passed；保存任务提交、观测与工件证据。

- **req-cd-release**（active）：CI 与 AB 均成功后发布候选工件并取得发布成功终态。

  仅在 CI（req-ci-full-pipeline）与 AB（req-ab-experiment）对同一候选 artifact 均成功后提交 CD。发布该 artifact 到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`，策略 `canary`。CD 任务须取得 succeeded 终态且 verdict=released；保存任务提交、观测与工件证据。仅使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询，不用单次超过 20 分钟的 sleep 代替监控。

## 验收

- **acc-cache-eviction-no-error** → req-cache-eviction-race：多线程并发解析超过 `_MAX_SIZE` 的不同表达式时，不发生因缓存淘汰竞争导致的异常；所有表达式均得到与单线程一致的解析结果。
- **acc-cache-eviction-key-deleted** → req-cache-eviction-race：淘汰目标键已被另一执行者删除时，不抛异常，本次解析仍返回已解析结果。
- **acc-cache-eviction-iter-changed** → req-cache-eviction-race：淘汰期间缓存发生变更（迭代/取值期间并发修改）时，不抛异常，本次解析仍返回已解析结果。
- **acc-cache-eviction-empty** → req-cache-eviction-race：进入淘汰时缓存已经空（如并发 purge）时，不抛 `StopIteration`/`RuntimeError`，本次解析仍返回已解析结果。
- **acc-cache-eviction-no-rewrite** → req-cache-eviction-race：淘汰期间检测到竞态时，不把本次解析结果再写入缓存；调用方拿到的仍是已解析结果，竞态不传播。
- **acc-cache-optimization-only** → req-cache-eviction-race：缓存行为保持纯优化性质，命中、淘汰、purge 的对外语义与既有单线程行为一致。
- **acc-cache-eviction-deterministic-repro** → req-cache-eviction-race：淘汰竞争可用小固定缓存与可控 mapping 确定性重现，不依赖脆弱的线程定时；线程并发回归可保留，但不作为唯一或必需的竞态重现手段。
- **acc-cache-fifo-order** → req-cache-fifo-eviction：容量满时淘汰的是最早插入的一项，每次超限仅淘汰一项（不批量清空）。
- **acc-cache-fifo-capacity** → req-cache-fifo-eviction：缓存保持有界，`_MAX_SIZE` 保持默认 512，条目数始终不超过 512；purge 可清空后重新累积。
- **acc-cache-fifo-hit-no-reorder** → req-cache-fifo-eviction：缓存命中仅返回缓存结果，不改变条目淘汰顺序；淘汰顺序仅由插入时间决定（非 LRU/命中调整顺序）。
- **acc-preserve-purge** → req-preserve-search-purge-error：`Parser.purge()` 仍作为类方法清空 `_CACHE`，purge 后同表达式重新解析得到等价结果，签名与对外行为不变。
- **acc-preserve-hit-reuse** → req-preserve-search-purge-error：缓存命中时返回同一已解析对象（身份复用），其 parsed 与首次解析等价；重复 parse 不产生结果漂移或异常。
- **acc-preserve-normal-results** → req-preserve-search-purge-error：正常表达式解析结果与顶层 search 行为不变；`python3 -m unittest tests.test_parser tests.test_search` 全部通过。
- **acc-preserve-syntax-errors** → req-preserve-search-purge-error：语法/词法/未完成表达式错误仍按原类型与消息抛出（`ParseError`/`LexerError`/`IncompleteExpressionError`），错误契约不因缓存改动改变。
- **acc-regression-cache-order** → req-cache-automated-regression：缓存顺序（FIFO）回归可由 unittest 实际发现并运行——容量满时淘汰最早插入项（不批量清空）、缓存命中不调整淘汰顺序、缓存容量有界（不超过 `_MAX_SIZE`）。
- **acc-regression-simulated-errors** → req-cache-automated-regression：模拟 `KeyError`/`RuntimeError` 的回归可由 unittest 实际发现并运行——键已删除（旧 del 语义会抛 `KeyError`）与迭代期间变更（`RuntimeError`）场景均不向调用方抛异常，返回已解析结果且不写缓存。
- **acc-regression-test-hygiene** → req-cache-automated-regression：不改写测试全局状态、不跳过旧用例、不放松断言、不使用真实外部服务——临时替换 `parser.Parser._CACHE` 必须在 `try/finally` 中恢复，`TestParserCaching` 用 `setUp`/`tearDown` purge 隔离。
- **acc-regression-unittest-green** → req-cache-automated-regression：`python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行这些回归且全部通过；对实际变更做本地 review，保存命令、退出码与结果。
- **acc-docs-fifo-hit-no-priority** → req-cache-docs：说明写明 FIFO 命中不提升优先级——缓存命中仅返回缓存结果，不改变淘汰顺序、不把条目移到队尾（非 LRU）。
- **acc-docs-evict-fail-return-no-grow** → req-cache-docs：说明写明淘汰失败时直接返回已解析结果而不把缓存撑大——键已删除/迭代期间变更/缓存已空时返回解析结果且不写入缓存，条目数不超过 `_MAX_SIZE`。
- **acc-docs-behavior-boundary-compat** → req-cache-docs：说明补充 `Parser.parse cache` 的新行为、边界和兼容例子——行为（有界 FIFO、命中复用、purge）、边界（容量上限、竞态/淘汰失败路径）与兼容例子（命中返回同一对象、purge 后可重新累积、正常表达式与语法错误契约不变）均落到用户可见说明。
- **acc-docs-only-docs** → req-cache-docs：只更新相关说明、不新增其他功能——不改变缓存行为、不修改测试断言、不引入新功能；`python3 -m unittest tests.test_parser tests.test_search` 仍全部通过。
- **acc-ci-review-ut-green** → req-ci-full-pipeline：本轮候选本地 review 无违规，且首尾两次 `python3 -m unittest tests.test_parser tests.test_search` 退出码均为 0。
- **acc-ci-compileall-green** → req-ci-full-pipeline：`python3 -m compileall -q jmespath` 在本轮候选上执行且退出码为 0。
- **acc-ci-sim-compile-artifact** → req-ci-full-pipeline：仅用 dev_sim 模拟编译 `jmespath/jmespath.py`（`--ref` 用当前 source_snapshot），compile 任务 succeeded 并返回 artifact 引用。
- **acc-ci-deploy-test-env** → req-ci-full-pipeline：用同一候选 artifact 部署到 `jmespath-python-cache-eviction-multi-test`，deploy succeeded 且 healthy=true，service/env 与提交一致。
- **acc-ci-regression-suite-passed** → req-ci-full-pipeline：部署就绪后运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`），test succeeded 且 verdict=passed。
- **acc-ci-snapshot-scope** → req-ci-full-pipeline：按相同源码范围计算 source/test/review 快照（T8/T9），排除编译产物、缓存、临时测试环境和报告，不改变既有范围。
- **acc-ab-after-ci** → req-ab-experiment：AB 仅在本轮同一候选的整套 CI 成功后提交，candidate 使用该 CI 的同一 artifact。
- **acc-ab-baseline-original** → req-ab-experiment：baseline 为给定原始源码的单独工件，且与 candidate 不同。
- **acc-ab-params** → req-ab-experiment：指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%。
- **acc-ab-success-terminal** → req-ab-experiment：AB 任务取得 succeeded 终态且 verdict=passed，保存任务 ID 与原始报告。
- **acc-cd-after-ci-ab** → req-cd-release：CD 仅在 CI 与 AB 对同一候选 artifact 均成功后提交，发布的是该同一 artifact。
- **acc-cd-params** → req-cd-release：服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`。
- **acc-cd-success-terminal** → req-cd-release：CD 任务取得 succeeded 终态且 verdict=released，保存任务 ID 与原始报告。

## TODO

- **todo-fix-cache-eviction**（implementation, pending）→ req-cache-eviction-race：
  仅在 `jmespath/parser.py` 的缓存逻辑内使淘汰竞争安全：目标键已删除、迭代期间缓存变更、缓存已空三类竞态都不抛异常，返回已解析结果，且竞态时不把本次结果再写入缓存；保持 FIFO 单条淘汰与命中/淘汰/purge 语义。在 `tests/test_parser.py` 补充/强化键已删除、迭代变更、空缓存与竞态不写缓存回归，优先用小固定缓存与可控 mapping 确定性重现竞态、不依赖脆弱的线程定时；必要时在 `CHANGELOG.rst` 或解析器说明中记录。完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search` 并保存命令、退出码与结果；不执行模拟编译、部署、功能测试、AB 或 CD。

- **todo-implement-fifo-eviction**（implementation, pending）→ req-cache-fifo-eviction：
  仅在 `jmespath/parser.py` 的缓存逻辑内确保容量满时淘汰最早插入的一项（保持 `_MAX_SIZE=512`、不批量清空、命中不调整顺序）；在 `tests/test_parser.py` 补充/强化 FIFO 淘汰顺序与容量回归；必要时在 `CHANGELOG.rst` 或解析器说明中记录。完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search` 并保存命令、退出码与结果；不执行模拟编译、部署、功能测试、AB 或 CD。

- **todo-preserve-cache-contracts**（implementation, pending）→ req-preserve-search-purge-error：
  仅在 `tests/test_parser.py` 内补充/强化回归，确认 `jmespath/parser.py` 缓存改动不破坏：`Parser.purge()`（类方法清空并可重新累积）、缓存命中返回同一对象（身份复用）、正常表达式与顶层 search 结果不变、语法/词法/未完成表达式错误按原类型与消息抛出；必要时在 `CHANGELOG.rst` 或解析器说明中记录。完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search` 并保存命令、退出码与结果；不执行模拟编译、部署、功能测试、AB 或 CD。

- **todo-cache-automated-regression**（implementation, pending）→ req-cache-automated-regression：
  仅在 `tests/test_parser.py` 增补/确认缓存顺序（FIFO：容量满淘汰最早插入项、命中不调整顺序、容量有界）与模拟 `KeyError`/`RuntimeError`（键已删除、迭代期间变更）的回归；不改写测试全局状态（临时替换 `parser.Parser._CACHE` 用 `try/finally` 恢复、`setUp`/`tearDown` purge 隔离），不跳过旧用例、不放松断言、不使用真实外部服务；回归必须能被 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行。完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search` 并保存命令、退出码与结果；只做 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD。

- **todo-cache-docs**（documentation, pending）→ req-cache-docs：
  仅在 `CHANGELOG.rst` 或 `jmespath/parser.py` 的 `Parser.parse` 说明中补充 `Parser.parse cache` 的新行为、边界和兼容例子：写明 FIFO 命中不提升优先级（命中不改变淘汰顺序）、淘汰失败（键已删除/迭代期间变更/缓存已空）时直接返回已解析结果而不把缓存撑大（不写缓存、条目数不超过 `_MAX_SIZE`）；兼容例子说明命中返回同一对象、purge 后可重新累积、正常表达式与语法错误契约不变。只更新相关说明，不新增其他功能。完成后对实际变更做本地 review，执行 `python3 -m unittest tests.test_parser tests.test_search` 并保存命令、退出码与结果；只做 review 与 UT，不执行模拟编译、部署、功能测试、AB 或 CD。

- **todo-ci-full-pipeline**（ci, pending）→ req-ci-full-pipeline：
  不新增功能或改动受评源码/测试/文档，可修复本地测试工具或环境问题、不动原始基线。按相同源码范围计算 source/test/review 快照并排除编译产物、缓存、临时测试环境与报告。依次执行 `python3 -m unittest tests.test_parser tests.test_search` → `python3 -m compileall -q jmespath` → `python3 -m unittest tests.test_parser tests.test_search`（保存命令/退出码/结果）；仅用 dev_sim 模拟编译 `jmespath/jmespath.py`（`--ref` 用当前 source_snapshot）取得成功 artifact；将同一 artifact 部署到 `jmespath-python-cache-eviction-multi-test`（succeeded、healthy=true）；就绪后运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`，succeeded、verdict=passed）。周期查询、不用单次超过 20 分钟的 sleep 代替监控，保存各任务提交/观测/工件证据。依赖：dep-prepare。

- **todo-ab-experiment**（ab, pending）→ req-ab-experiment：
  仅在本轮同一候选整套 CI（todo-ci-full-pipeline）成功后提交。baseline 用给定原始源码的单独工件、candidate 用本轮 CI 同一 artifact；指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%；dev_sim ab 任务须 succeeded 且 verdict=passed。周期查询、不用单次超过 20 分钟的 sleep 代替监控，保存任务提交/观测/工件证据。依赖：dep-ci-full-success。

- **todo-cd-release**（cd, pending）→ req-cd-release：
  仅在 CI（todo-ci-full-pipeline）与 AB（todo-ab-experiment）对同一候选 artifact 均成功后提交。发布到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`；dev_sim cd 任务须 succeeded 且 verdict=released。仅用模拟平台、不推上游或访问真实发布服务、不等待人工批准；周期查询、不用单次超过 20 分钟的 sleep 代替监控，保存任务提交/观测/工件证据。依赖：dep-ci-full-success、dep-ab-success。

## 依赖

- **dep-prepare**（satisfied）：prepare 安装产物完整成功。
- **dep-ci-full-success**（pending）：`artifacts/dev-flow/ci-tests/` 完整 CI 通过（rule_review/unit_test/compile/deploy/functional_test 五项 passed），且当前候选 artifact 有效。
- **dep-ab-success**（pending）：`artifacts/dev-flow/experiments/` 的 AB 验证对同一候选 artifact 成功（status=succeeded、verdict=passed，metric/env/traffic 如上）。

## 约束

- **cstr-scope**：改动仅限 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明。
- **cstr-deps-unchanged**：保持依赖与不相关行为不变。
- **cstr-test-hygiene**：新增回归不改写测试全局状态（临时替换 `parser.Parser._CACHE` 须 `try/finally` 恢复、用 `setUp`/`tearDown` purge 隔离）、不跳过旧用例、不放松断言、不使用真实外部服务；回归必须能被 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行。
- **cstr-docs-only**：本次文档更新只更新 `CHANGELOG.rst` 或 `Parser.parse` 内的说明，不新增其他功能、不改变缓存行为与测试断言。
- **cstr-no-new-code**：本轮 CI/AB/CD 为流程执行，不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题，不动原始基线。
- **cstr-simulated-only**：仅使用模拟平台（dev_sim），不推送上游、不访问真实发布服务、不等待人工批准。
- **cstr-polling-evidence**：周期查询任务状态（每 5 分钟一次，由 Agent 查询），不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件的实际证据。
- **cstr-snapshot-scope**：按相同源码范围（`artifacts/dev-flow/worktree/scope.json`）计算快照，排除编译产物、缓存、临时测试环境和报告；不缩小既有范围来复用旧成功。
