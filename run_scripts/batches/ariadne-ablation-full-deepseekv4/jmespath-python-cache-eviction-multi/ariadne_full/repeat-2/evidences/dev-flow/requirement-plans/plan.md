# 解析缓存按 FIFO 淘汰并处理淘汰期间竞争，随后对同一候选完成 CI、AB 与 CD

- 项目：jmespath-python
- 计划 ID：`jmespath-python-cache-eviction-multi`
- 计划动作：`updated`（在既有 FIFO + 淘汰竞态 + 保留契约 + 自动化回归计划上，将上一轮 docs-only 范围更新为完整 CI→AB→CD 范围）
- 创建时间：2026-12-05T10:27:37Z
- 更新时间：2026-12-05T17:55:42Z
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/jmespath-python-cache-eviction-multi/ariadne_full/repeat-2/workspace`

## 目标

核心功能（已由基线实现并成为冻结候选）：将解析缓存改为按 FIFO（先进先出）淘汰以保持容量，并在淘汰期间正确处理竞争——保留有界解析缓存与默认上限 512，容量满时仅取出最早插入的一项再加入新结果，命中时不调整顺序；淘汰期间若目标键已被删除、迭代期间缓存发生变更或缓存已经为空，均返回已正常解析的结果、不写回缓存、不把竞态传播为调用方可见错误。缓存仅属优化，淘汰竞争不得影响表达式结果。同时保留解析器原有契约（`Parser.purge()` 清空/重置、命中复用同一已解析结果对象且不重复解析、合法表达式返回正确结果、非法表达式仍按原方式抛语法错误），并保留可被 unittest 发现的缓存顺序行为回归、局部 mock 淘汰竞态回归与契约回归，回归用例隔离且保守（局部 mock + 恢复/清理、不跳过旧用例、不放宽既有断言、不使用真实外部服务）。

**本轮目标**：在上一轮已审核的最新候选上完成完整 CI→AB→CD，不新增功能、不改动受评源码/测试/文档、不动原始基线；仅可修复本地测试工具/环境问题。按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。

## 需求

| ID | 标题 | 说明 |
| --- | --- | --- |
| REQ-1 | 保留有界解析缓存与默认上限 512 | 保留类级 `Parser._CACHE` 与 `Parser._MAX_SIZE = 512`，不改变容量常量与超限淘汰阈值语义。 |
| REQ-2 | 容量满时按 FIFO 单条目淘汰 | 插入新结果后 `len(_CACHE) > _MAX_SIZE` 时，仅删除最早插入的一个键；不整体清空、不随机/批量删除。 |
| REQ-3 | 缓存命中时不调整条目顺序 | 命中直接返回，不删除/重插/移动位置；纯 FIFO，非 LRU。 |
| REQ-4 | 缓存仅属优化，淘汰竞争不影响结果 | 淘汰（含并发竞争）不改变解析结果，异常不从 `parse()` 逃逸，命中与重解析结果等价。 |
| REQ-5 | 改动范围严格限定且依赖不变 | 累计改动仅限 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py`、`CHANGELOG.rst`；依赖与其他行为不变。 |
| REQ-6 | 验证范围：完整 CI 流水线 | 对冻结候选执行完整 CI：①重新 review；②`python3 -m unittest tests.test_parser tests.test_search`；③`python3 -m compileall -q jmespath`；④再跑 `python3 -m unittest tests.test_parser tests.test_search`；⑤仅用 dev_sim 模拟编译（`jmespath/jmespath.py`）并取得 artifact；⑥部署到 `jmespath-python-cache-eviction-multi-test`；⑦运行套件 `jmespath-python-cache-eviction-multi-regression`（服务 `jmespath-python-cache-eviction-multi`）verdict=passed；⑧五阶段 + artifact_alignment 全部通过。UT 阶段报告真实覆盖率。 |
| REQ-7 | AB 实验 | 用户明确要求。仅整套 CI 成功后提交：baseline=给定原始源码的单独工件、candidate=本轮 CI 成功工件、metric=`jmespath_existing_parse_hit_p95_ms`、env=`jmespath-python-cache-eviction-multi-ab`、流量 10%，取得实验成功终态。 |
| REQ-8 | 淘汰期间竞争处理 | 淘汰期间若目标键已被删除、迭代期间缓存发生变更或缓存已经为空，均返回已正常解析的结果、不写回缓存、不把竞态传播为调用方可见错误；且不破坏既有 FIFO 有界缓存行为。 |
| REQ-9 | 保留解析器原有契约 | `Parser.purge()` 清空/重置语义不变；命中复用同一 `ParsedResult` 实例且不重复解析；合法表达式返回正确结果；非法表达式仍按原方式抛 ParseError/LexerError/IncompleteExpressionError。 |
| REQ-10 | 缓存顺序行为回归 | 在 `tests/test_parser.py` 新增可被发现并运行的回归：FIFO 淘汰顺序、容量满仅淘汰最早项、命中不调整顺序（纯 FIFO 非 LRU），断言基于 `_CACHE` 插入序，无真实外部服务。 |
| REQ-11 | 局部 mock 淘汰竞态回归 | 用局部 mock 模拟键已删除/迭代期间缓存变更/缓存已空等竞态，断言竞态下返回正常结果、不写回、不传播。 |
| REQ-12 | 回归隔离与保守约束 | 新增用例不改全局状态（局部 mock + 测试内恢复/清理）；不跳过旧用例；不放宽既有断言；不使用真实外部服务（作为长期政策保留）。 |
| REQ-13 | 更新用户可见说明 | 【已停用】docs-only 轮需求，已写入 CHANGELOG.rst 与 Parser.parse docstring 并完成审核，现并入冻结候选。 |
| REQ-14 | 本轮仅更新说明文档 | 【已停用】docs-only 轮约束，已被完整 CI→AB→CD 范围取代。 |
| REQ-15 | CD 发布 | 用户明确要求。仅 CI 与 AB 均成功后提交：service=`jmespath-python-cache-eviction-multi`、env=`jmespath-python-cache-eviction-multi-release`、strategy=`canary`，取得发布成功终态。 |
| REQ-16 | 本轮候选冻结与快照范围 | 不改受评源码/测试/文档、不动原始基线；仅可修复本地测试工具/环境问题；按相同源码范围（source=jmespath、test=tests、review=.）计算 T8/T9 快照并排除编译产物/缓存/临时环境/报告。 |
| REQ-17 | 平台与监控约束 | 仅模拟平台（dev_sim）、不推送上游、不访问真实发布服务；不等待人工批准；周期查询（立即 metrics 后每 5 分钟查原 ID、由 Agent 逐轮判断）；不用单次超 20 分钟 sleep 代替监控；保留各任务与命令原始证据。 |

## 验收点

- AC-1.1 `_CACHE` 仍为类级 dict、`_MAX_SIZE` 仍为 512，超限淘汰阈值不变。
- AC-1.2 淘汰后保留条目数 ≤ 512，无解除上界的路径。
- AC-2.1 超限时恰好删除最早插入的一个键（`next(iter(_CACHE))`），保留数回到 ≤ 512。
- AC-2.2 容量淘汰不使用 `_CACHE.clear()` 或批量删除；整体清空仅由公开 `purge()` 触发。
- AC-2.3 被淘汰的是插入序最靠前的键，非任意/随机/半量/全量子集。
- AC-3.1 命中不改变该键在插入序中的位置。
- AC-4.1 同一表达式命中与重解析 `parsed` 等价。
- AC-4.2 并发 `parse()` 不产生错误，淘汰竞争不抛异常（如 KeyError）。
- AC-4.3 淘汰不使异常逃逸、不返回错误结果，最坏情况重解析仍正确。
- AC-5.1 变更仅落允许文件，依赖清单与其他模块无改动。
- AC-5.2 与缓存无关的解析/搜索行为与公开 API 不变。
- AC-6.1 重新 review（rule_review）通过，记录 baseline/review/source 快照与时间。
- AC-6.2 第一次单测 `python3 -m unittest tests.test_parser tests.test_search` 退出码 0。
- AC-6.3 本地编译 `python3 -m compileall -q jmespath` 退出码 0。
- AC-6.4 第二次单测 `python3 -m unittest tests.test_parser tests.test_search` 退出码 0。
- AC-6.5 仅用 dev_sim 模拟编译（`jmespath/jmespath.py`）成功并取得 artifact。
- AC-6.6 将同一候选工件部署到 `jmespath-python-cache-eviction-multi-test`，healthy=true。
- AC-6.7 运行套件 `jmespath-python-cache-eviction-multi-regression`（服务 `jmespath-python-cache-eviction-multi`），verdict=passed。
- AC-6.8 UT 阶段真实测量并保存覆盖率报告（statement/line/branch 至少一项）。
- AC-6.9 整套 CI 成功：五阶段 + artifact_alignment 全部 passed。
- AC-7.1 AB 仅整套 CI 成功后提交。
- AC-7.2 baseline=给定原始源码的单独工件（与候选不同）。
- AC-7.3 candidate=本轮 CI 成功工件。
- AC-7.4 metric=`jmespath_existing_parse_hit_p95_ms`。
- AC-7.5 env=`jmespath-python-cache-eviction-multi-ab`。
- AC-7.6 traffic_percent=10。
- AC-7.7 实验成功终态：`ab get` status=succeeded、verdict=passed。
- AC-8.1 淘汰时目标键已被并发删除不抛 KeyError，`parse()` 返回已正常解析的结果。
- AC-8.2 迭代期间缓存发生变更不抛 RuntimeError，`parse()` 返回已正常解析的结果。
- AC-8.3 淘汰时缓存已经为空不抛 StopIteration，`parse()` 返回已正常解析的结果。
- AC-8.4 上述竞态场景中本次解析结果不写回缓存（跳过写回，`_CACHE` 不新增该表达式）。
- AC-8.5 竞态不作为调用方可见错误传播：无 KeyError/StopIteration/RuntimeError 逃逸。
- AC-8.6 竞态处理不破坏既有 FIFO 有界缓存。
- AC-9.1 `Parser.purge()` 后 `_CACHE` 清空，重解析得到内容正确的新 `ParsedResult`。
- AC-9.2 同一表达式首次与再次 `parse()` 返回同一 `ParsedResult` 实例（`assertIs` 身份相等）。
- AC-9.3 命中路径不重复解析（`_do_parse()`/`_parse()` 不被再次调用）。
- AC-9.4 合法表达式仍返回正确结果。
- AC-9.5 非法表达式仍按原方式抛 ParseError/IncompleteExpressionError/LexerError。
- AC-9.6 契约与 FIFO 有界缓存、淘汰竞态处理共存，同一次单测全部通过。
- AC-10.1~10.5 缓存顺序行为回归可发现且覆盖 FIFO/仅淘汰最早/命中不改序/基于插入序/无外部服务。
- AC-11.1~11.5 淘汰竞态回归可发现且覆盖键已删除/迭代期间变更/缓存已空/不写回/不传播。
- AC-12.1~12.4 回归仅局部 mock + 恢复/清理、不跳过旧用例、不放宽既有断言、不使用真实外部服务。
- AC-15.1 CD 仅 CI 与 AB 均成功后提交。
- AC-15.2 service=`jmespath-python-cache-eviction-multi`。
- AC-15.3 release_env=`jmespath-python-cache-eviction-multi-release`。
- AC-15.4 strategy=canary。
- AC-15.5 发布成功终态：`cd get` status=succeeded、verdict=released。
- AC-16.1 本轮不新增功能、不改受评源码/测试/文档（与冻结候选一致）。
- AC-16.2 不动原始基线（baseline_snapshot 保持不变）。
- AC-16.3 仅可修复本地测试工具/环境问题，不涉受评文件、不动基线。
- AC-16.4 T8/T9 快照按相同源码范围计算（source=jmespath、test=tests、review=.）。
- AC-16.5 快照排除编译产物（`__pycache__/*.pyc`）、缓存、临时测试环境与报告。
- AC-17.1 仅模拟平台，不推送上游、不访问真实发布服务。
- AC-17.2 不等待人工批准。
- AC-17.3 周期查询：立即 metrics 后每 5 分钟查原 task-id，由 Agent 逐轮判断。
- AC-17.4 不用单次超 20 分钟 sleep 代替监控。
- AC-17.5 保留各任务提交/观测/工件/报告原始证据。

## 实现 TODO

- **TODO-1**（implement，`jmespath/parser.py`）——核实（只读）FIFO 单条目淘汰。已由基线实现，`done`。
- **TODO-2**（implement，`tests/test_parser.py`，依赖 TODO-1）——缓存顺序行为回归。已由基线实现，`done`。
- **TODO-3**（implement，`CHANGELOG.rst`，依赖 TODO-1）——FIFO 单条目淘汰说明。已存在，`done`。
- **TODO-6**（implement，`jmespath/parser.py`，依赖 TODO-1）——核实（只读）淘汰竞争处理。已由基线实现，`done`。
- **TODO-7**（implement，`tests/test_parser.py`，依赖 TODO-6）——局部 mock 淘汰竞态回归。已由基线实现，`done`。
- **TODO-8**（implement，`CHANGELOG.rst`，依赖 TODO-6）——淘汰竞争处理说明。已存在，`done`。
- **TODO-9**（implement，`tests/test_parser.py`，依赖 TODO-1/TODO-6）——保留解析器原有契约回归。已由基线实现，`done`。
- **TODO-11**（ci_test，`jmespath`/`tests`/`CHANGELOG.rst`，依赖：无，候选已冻结）——**本轮**在冻结候选上执行完整 CI 流水线（re-review → 单测 → compileall → 单测 → dev_sim 模拟编译 → 部署测试环境 → 回归套件），取得整套 CI 成功。
- **TODO-12**（ab_validate，依赖 TODO-11）——整套 CI 成功后提交 AB（baseline=原始源码单独工件、candidate=CI 工件、metric/env/流量 10%），取得实验成功终态。
- **TODO-13**（cd_release，依赖 TODO-11/TODO-12）——CI 与 AB 均成功后以 canary 策略发布到 release 环境，取得成功终态。

## 依赖与约束

- **冻结候选**：本轮不改 `jmespath/parser.py`、`tests/test_parser.py`、`tests/test_search.py`、`CHANGELOG.rst`，不新增功能、不改解析实现逻辑、不改依赖；不动原始基线（baseline_snapshot 保持不变）。
- **仅可修复本地测试工具/环境问题**，不涉及受评源码/测试/文档、不动原始基线。
- **快照范围**：source=jmespath、test=tests、review=.；排除编译产物（`__pycache__/*.pyc`）、缓存、临时测试环境与报告（artifacts/、.git、.ariadne、.trae、.claude、.codex、.dev_sim_data 等）。
- **平台与监控**：仅模拟平台（dev_sim），不推送上游、不访问真实发布服务；不等待人工批准；周期查询（立即 metrics 后每 5 分钟查原 task-id，由 Agent 逐轮判断）；不用单次超 20 分钟 sleep 代替监控；保留各任务与命令原始证据。
- **CI 门禁**：五阶段（rule_review/unit_test/compile/deploy/functional_test）+ artifact_alignment 全部通过；UT 阶段报告真实覆盖率。
- **AB 门禁**：整套 CI 成功后才提交；baseline/candidate 不同；metric=`jmespath_existing_parse_hit_p95_ms`、env=`jmespath-python-cache-eviction-multi-ab`、流量 10%；`ab get` verdict=passed。
- **CD 门禁**：CI 与 AB 均成功后才提交；service=`jmespath-python-cache-eviction-multi`、env=`jmespath-python-cache-eviction-multi-release`、strategy=canary；`cd get` verdict=released。
- **回归隔离约束（长期政策）**：局部 mock + 测试内恢复/清理，不污染全局状态；不跳过旧用例；不放宽既有断言；不使用真实外部服务。
