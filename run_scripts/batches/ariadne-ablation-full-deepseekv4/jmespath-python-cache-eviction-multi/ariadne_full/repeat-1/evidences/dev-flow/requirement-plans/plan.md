# 需求与执行计划：jmespath/parser.py 解析缓存按 FIFO 保持容量并安全处理淘汰期间竞争；补充 Parser.parse cache 的用户可见说明；复核累计交付一致性；在 T8 已审核候选上完成 CI→AB→CD 完整交付（T9）

- 计划 ID：`jmespath-parser-fifo-cache`
- 节点：`dev_flow_ablation/requirement_plan`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/jmespath-python-cache-eviction-multi/ariadne_full/repeat-1/workspace`
- 生成时间：`2026-12-05T10:03:18Z`
- 最近更新：`2026-12-05T15:02:19Z`

## 目标

在 `jmespath/parser.py` 将解析缓存改为按 FIFO 保持容量，并安全处理淘汰期间竞争：

- 保留现有有界解析缓存 `Parser._CACHE` 及其默认上限 `Parser._MAX_SIZE = 512`。
- 容量满时仅淘汰最早插入的一项再加入新结果，不进行大量清空。
- 缓存命中不调整插入顺序。
- 缓存仅为优化手段，缓存淘汰竞争不得影响表达式结果。
- 淘汰期间若键已被其他执行者删除、迭代期间缓存发生变更、或缓存已为空，仍返回已正常解析的结果，不把本次结果再次写回缓存，也不把竞态传播给调用方。
- 保留既有契约与改动前一致：`Parser.purge()` 清空整个缓存、缓存命中复用同一 `ParsedResult` 对象、正常表达式解析结果不变、语法错误报告/抛出行为不变。

前序轮次已完成：

1. `jmespath/parser.py` 的 FIFO 单条淘汰与竞态守卫（`_free_cache_entries` 用 `try/except (StopIteration, RuntimeError)` + `pop(oldest, None)`）。
2. `tests/test_parser.py` 的两类自动化回归：缓存顺序（插入/淘汰顺序、命中不调整顺序）与显式模拟/构造 KeyError、RuntimeError 的淘汰竞争（小固定缓存 + 可控 mapping，不依赖脆弱的线程定时）。

**本轮（文档轮次）仅在用户可见说明上补充 `Parser.parse cache` 的新行为、边界与兼容例子：**

- 在 `CHANGELOG.rst` 和/或 `jmespath/parser.py` 的 `Parser.parse` 方法内说明（docstring/注释）中补充。
- 明确写明：FIFO 命中不提升优先级（命中不调整顺序/优先级，纯 FIFO 非 LRU）。
- 明确写明：淘汰失败时直接返回已解析结果而不把缓存撑大（不将本次结果写回缓存）。
- 只更新说明，不新增功能，不改变代码行为；保持依赖与不相关行为不变。
- 持久正确性约束：缓存仅作优化手段，缓存淘汰竞争不得影响表达式结果。

本轮后续仅做本地 review 与 `python3 -m unittest tests.test_parser tests.test_search`；不执行模拟编译、部署、功能测试、AB/CD，无需人工确认。

**本轮（复核轮次）不修改代码/测试/文档，仅将「复核累计交付一致性」固化为需求计划：**

- 按允许范围逐项核对已完成的 `Parser.parse cache` 改动（`jmespath/parser.py` 缓存逻辑）、边界（有界缓存默认上限 512、满时单条 FIFO 淘汰最早项、命中不提升优先级、淘汰失败直接返回已解析结果且不写回/不把缓存撑大）、回归测试（`tests/test_parser.py`）与说明（`CHANGELOG.rst` 或 `Parser.parse` 内文档）之间是否相互一致。
- 生成可追踪的复核验收标准（ACC-23..ACC-30）与复核 TODO（TODO-13/TODO-14），逐项覆盖允许范围内的各项已交付改动。
- 如无缺陷不新增功能或改动；执行边界仅本地 review 与 `python3 -m unittest tests.test_parser tests.test_search`，不执行编译/部署/功能测试/AB/CD，无需人工确认。
- 持久正确性约束：缓存仅属优化手段，缓存淘汰竞争不得影响表达式结果。

**本轮（T9）在 T8 已审核的最新候选上完成 CI→AB→CD 完整交付（本节点只产出计划，不修改代码/测试/文档）：**

- 快照：按 `artifacts/dev-flow/worktree/scope.json` 的同一 source/test/review 范围计算 T8/T9 快照，排除编译产物（`__pycache__/*.pyc`、`build`、`dist`）、缓存（`.coverage`、`.tox`）、临时测试环境与报告（`artifacts`、`.dev_sim_data`、`.ariadne`/`.claude`/`.codex`/`.trae`）；T9 的 `source_snapshot` 必须与 T8 已审核源一致（`5312e060…`），`compile --ref` 使用该快照。
- CI：重新 review，并执行 `python3 -m unittest tests.test_parser tests.test_search` → 本地 `python3 -m compileall -q jmespath`（仅 `dev_sim` 模拟编译 `jmespath/jmespath.py`）→ 再次 `python3 -m unittest tests.test_parser tests.test_search`；由 `dev_sim compile` 产生候选工件，部署到 `jmespath-python-cache-eviction-multi-test` 后就绪，运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`）。
- AB：仅在整套 CI 成功后提交；用给定原始源码（`case_snapshot/setups/jmespath.py`，`baseline_commit 1f27c7de…`）的单独工件作基线，指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%，取得实验成功终态（`verdict=passed`）。
- CD：仅在 CI 与 AB 均成功后提交；以 `canary` 策略发布同一候选工件到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`，取得发布成功终态（`verdict=released`）。
- 平台与监控：仅使用 `dev_sim` 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；每个任务提交/接手后立即查 `metrics`，此后每 5 分钟由 Agent 周期查询同一 ID 并决策；不用单次超过 20 分钟（1200 秒）的 sleep 或后台脚本轮询代替监控。
- 证据：保留每个任务的 `request-id`/task ID、`create`/`metrics`/`status`/`get`/`logs` 原始响应与退出码，以及工件与报告引用。

## 现状分析

当前 `jmespath/parser.py`（基线 `575ac880`，前序轮次已落地 FIFO 最小改动与竞态守卫，代码行为冻结）具备：

- 类级共享缓存 `_CACHE = {}`，默认上限 `_MAX_SIZE = 512`（`jmespath/parser.py:73-74`）。
- `parse()` 命中直接返回缓存、不重插（`jmespath/parser.py:116-118`）；未命中解析后写入并在超限时调用 `_free_cache_entries()`。`parse()` 现含说明 docstring（FIFO、有界 512、单条淘汰、命中不提升优先级、淘汰竞争安全、缓存仅优化）。
- `_free_cache_entries()` 已改为 `try: oldest = next(iter(self._CACHE)) except (StopIteration, RuntimeError): return` + `self._CACHE.pop(oldest, None)`（`jmespath/parser.py:522-542`），单条 FIFO 淘汰最早插入项，且优雅吞掉三种淘汰竞争（缓存已空→StopIteration、迭代期间变更→RuntimeError、键已被删除→pop 默认值避免 KeyError）。
- `purge()` 仍为 `cls._CACHE.clear()`（`jmespath/parser.py:544-547`），清空整个缓存；命中路径仍直接返回缓存对象（对象复用）。

`CHANGELOG.rst` 的 Unreleased 章节与 `Parser.parse` docstring 现均已写明：有界缓存默认上限 512、满时单条 FIFO 淘汰最早项、命中不提升优先级（纯 FIFO 非 LRU）、淘汰失败直接返回已解析结果而不把缓存撑大/不写回、缓存仅优化且淘汰竞争不影响结果，并含兼容例子。

`tests/test_parser.py` 的 `TestParserCaching` 已覆盖 `test_max_size_is_512`、`test_cache_insertion_order_matches_parse_order`、`test_fifo_evicts_single_oldest_entry`、`test_cache_hit_does_not_reorder`、`test_cache_hit_reuses_same_object`、`test_cache_purge`、`test_purge_clears_entire_cache`、`test_eviction_on_empty_cache_does_not_raise`、`test_eviction_when_oldest_key_already_removed`、`test_eviction_when_oldest_key_missing_does_not_raise_keyerror`、`test_eviction_when_cache_mutated_during_iteration`、`test_thread_safety_of_cache`。`TestErrorMessages` 与 `TestParserWildcards` 覆盖既有语法错误与正常解析行为。这些测试为累计交付的既有事实基线，复核轮次不改动测试。

（`setup.py` 声明 `python_requires='>=3.7'`，dict 保持插入顺序，`next(iter(...))` 即最早插入项，可作为 FIFO 依据。）

## 需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 保留有界解析缓存 `Parser._CACHE` 及默认上限 `_MAX_SIZE = 512`，上限不得改动。 |
| REQ-2 | 容量满时仅淘汰最早插入的一项再加入新结果，不批量清空；淘汰按 FIFO 插入先后。 |
| REQ-3 | 缓存命中直接返回、不移动/不重插条目；命中不改变插入顺序（纯 FIFO，非 LRU）。 |
| REQ-4 | 缓存仅为优化；并发淘汰竞争不引发异常（如 KeyError）、不改变返回结果，每次溢出最多淘汰一条。 |
| REQ-5 | 改动范围仅限允许文件（累计允许：`jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst`/解析器说明）。 |
| REQ-6 | 保持依赖与不相关行为不变（依赖文件无 diff，既有解析/search 行为与 `tests/test_search.py` 不受影响）。 |
| REQ-7 | 淘汰期间若最老键已被删除、迭代期间缓存变更、或缓存已为空，淘汰优雅跳过：返回已正常解析的结果、不把本次结果再次写回缓存、不把竞态传播给调用方。 |
| REQ-8 | 保留 `Parser.purge()` 原有清空语义：仍为类方法，调用后清空整个类级缓存 `cls._CACHE.clear()`，不残留条目，不被淘汰改造改变。 |
| REQ-9 | 缓存命中对象复用：命中时返回缓存中已有的同一 `ParsedResult` 对象（不复制、不重解析、不重建）。 |
| REQ-10 | 正常表达式解析结果与改动前一致：合法表达式的 AST 与 search 结果不变，缓存作为优化不改变结果。 |
| REQ-11 | 语法错误报告/抛出行为与改动前一致：非法表达式的异常类型与错误消息不变。 |
| REQ-12 | 增补缓存顺序自动化回归：显式断言插入顺序、单条最早淘汰顺序、命中不调整顺序（前序已完成）。 |
| REQ-13 | 增补显式模拟/构造 KeyError 与 RuntimeError 的淘汰竞争回归（前序已完成）。 |
| REQ-14 | ~~（tests 轮次范围）本轮改动仅限 `tests/test_parser.py`；`jmespath/parser.py` 为该轮冻结基线~~（已由 REQ-20 取代，tests 轮次已完成）。 |
| REQ-15 | 不改写测试全局状态：类级 `Parser._CACHE` 用 `Parser.purge()` 复位隔离用例；临时替换缓存对象必须在 try/finally 恢复。 |
| REQ-16 | 不跳过旧用例（不用 skip/skipIf/skipUnless）、不放松既有断言、不使用真实外部服务。 |
| REQ-17 | 在 `CHANGELOG.rst` 和/或 `Parser.parse` 方法内说明中补充 `Parser.parse cache` 的新行为、边界与兼容例子；只更新说明，不新增功能，不改变代码行为。 |
| REQ-18 | 明确写明 FIFO 命中不提升优先级（命中不调整顺序/优先级，纯 FIFO 非 LRU）。 |
| REQ-19 | 明确写明淘汰失败时直接返回已解析结果而不把缓存撑大（不将本次结果写回缓存）。 |
| REQ-20 | 改动仅限用户可见说明（`CHANGELOG.rst` 和/或 `Parser.parse` 方法 docstring/注释），不改变代码逻辑、不新增功能。 |
| REQ-21 | 保持依赖与不相关行为不变：依赖文件无 diff，`tests/test_parser.py`、`tests/test_search.py` 与既有解析/search 行为不变。 |
| REQ-22 | 持久正确性约束：缓存仅为优化手段，缓存淘汰竞争不得影响表达式结果；说明不得暗示改变表达式语义。 |
| REQ-23 | 复核累计交付一致性：`jmespath/parser.py` 缓存逻辑、四条边界、`tests/test_parser.py` 回归测试、`CHANGELOG.rst`/`Parser.parse` 内文档四者相互一致，无矛盾。 |
| REQ-24 | 逐项核对四条边界（上限 512、满时单条 FIFO 淘汰最早项、命中不提升优先级、淘汰失败直接返回结果且不写回/不撑大）在代码/测试/说明中一致。 |
| REQ-25 | 复核仅按允许范围逐项进行；如无缺陷，不新增功能或改动（保持现状）。 |
| REQ-26 | 复核执行边界：仅本地 review 与 `python3 -m unittest tests.test_parser tests.test_search`；不执行编译/部署/功能测试/AB/CD；无需人工确认。 |
| REQ-27 | 复核持久正确性约束：缓存仅优化、淘汰竞争不影响表达式结果，且在代码/测试/说明三处一致。 |
| REQ-28 | T9 完整五阶段 CI（同一候选、同一工件）：重新 review、两轮 UT、本地 `compileall` + `dev_sim` 模拟编译、部署测试环境、运行 regression 套件，全流程绑定同一 `source_snapshot` 与同一候选 artifact。 |
| REQ-29 | T8/T9 快照同范围且排除产物（`__pycache__`、`.coverage`、`build`、`dist`、`artifacts`、`.dev_sim_data`、临时测试环境与报告）；T9 `source_snapshot` 与 T8 已审核源一致，`compile --ref` 使用该快照。 |
| REQ-30 | AB 仅在整套 CI 成功后提交：基线为给定原始源码的单独编译工件，候选为本轮 CI 成功工件，二者不同；指标/环境/流量 = `jmespath_existing_parse_hit_p95_ms` / `jmespath-python-cache-eviction-multi-ab` / 10%，取得 `verdict=passed`。 |
| REQ-31 | CD 仅在 CI 与 AB 均成功后提交：以 `canary` 发布同一候选工件到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`，取得 `verdict=released`。 |
| REQ-32 | 平台与监控约束：仅 `dev_sim` 模拟平台；不推送上游、不访问真实发布服务、不等待人工批准；立即 `metrics` 后每 5 分钟周期查询；无单次 >1200 秒 sleep、无后台脚本轮询。 |
| REQ-33 | 证据留存：保留每个任务的提交（`request-id`/task ID）、观测（`create`/`metrics`/`status`/`get`/`logs` 原始响应与退出码）、工件与报告引用；attempts 按序号留存、历史不改写。 |

## 验收

| ID | 验收点 | 对应需求 |
| --- | --- | --- |
| ACC-1 | `_MAX_SIZE` 仍为 512；解析超 512 个不同表达式后缓存大小 ≤ 512。 | REQ-1 |
| ACC-2 | 顺序解析 `_MAX_SIZE+1` 个不同表达式后，仅最早插入键被淘汰、缓存大小恰为 512、无批量清空。 | REQ-2 |
| ACC-3 | 先解析 a、再 b、再命中 a，触发溢出时 a 先于 b 被淘汰，证明命中未改序。 | REQ-3 |
| ACC-4 | 多线程共享缓存并发解析不抛异常（无 KeyError），每个返回结果与全新解析相等。 | REQ-4 |
| ACC-5 | git diff 仅落在允许文件集合内，无其他文件变更。 | REQ-5 |
| ACC-6 | `requirements.txt`/`setup.py`/`tox.ini` 无 diff；`test_parser` 与 `test_search` 通过；既有结果不变。 | REQ-6 |
| ACC-7 | 确定性覆盖三种淘汰竞争：空缓存淘汰不抛异常、最老键已删除不抛异常、并发解析结果等于全新解析；均不写回本次结果、缓存不异常增长。 | REQ-7、REQ-4 |
| ACC-8 | 解析若干表达式后调用 purge()，`Parser._CACHE` 完全清空；再次解析结果等于全新解析；purge() 实现仍为 `cls._CACHE.clear()`。 | REQ-8 |
| ACC-9 | 同一表达式命中缓存返回同一对象（`p.parse(expr) is cached_result`），不触发重解析、不复制。 | REQ-9 |
| ACC-10 | 代表性合法表达式的 parsed AST 与 search 结果与基线一致；既有解析用例全部通过。 | REQ-10 |
| ACC-11 | 代表性非法表达式的异常类型与错误消息与基线一致；既有错误消息用例全部通过。 | REQ-11 |
| ACC-12 | purge() 后顺序解析若干表达式，断言 `list(_CACHE)` 键顺序与插入顺序一致；解析 `_MAX_SIZE+1` 个后仅最早键被淘汰、其余 512 项保留、缓存恰为 512。 | REQ-12、REQ-2 |
| ACC-13 | 解析 a、b 后命中 a，命中前后 `_CACHE` 键顺序不变；随后溢出时 a 先于 b 被淘汰。 | REQ-12、REQ-3 |
| ACC-14 | 显式模拟『最老键已被并发移除（KeyError）』，`_free_cache_entries` 不抛 KeyError、不写回本次结果、缓存不异常增长。 | REQ-13、REQ-7 |
| ACC-15 | 显式模拟『迭代期间缓存变更（RuntimeError）』，`_free_cache_entries` 不抛 RuntimeError、不写回本次结果。 | REQ-13、REQ-7 |
| ACC-16 | （tests 轮次已完成）该轮 diff 仅 `tests/test_parser.py`（必要 `CHANGELOG.rst`）、`parser.py` 无 diff；测试卫生约束满足；测试命令退出码 0。 | REQ-14/15/16、REQ-5、REQ-6 |
| ACC-17 | `CHANGELOG.rst` Unreleased 章节和/或 `Parser.parse` docstring 中存在 cache 新行为、边界与兼容例子的说明，明确包含：上限 512、单条 FIFO 淘汰最早项、命中不提升优先级、淘汰失败直接返回结果不写回、缓存仅优化且淘汰竞争不影响结果。 | REQ-17/18/19/22 |
| ACC-18 | 说明明确包含「FIFO 命中不提升优先级」或等价表述（命中不调整顺序/优先级、纯 FIFO 非 LRU），且与 `parse()` 命中直接 `return cached` 一致。 | REQ-18 |
| ACC-19 | 说明明确包含「淘汰失败时直接返回已解析结果而不把缓存撑大」或等价表述（不写回本次结果、缓存不因竞争异常增长），且与 `_free_cache_entries` 只淘汰不写回一致。 | REQ-19 |
| ACC-20 | 本轮 git diff 仅落在 `CHANGELOG.rst` 和/或 `jmespath/parser.py` 的 `Parser.parse` docstring/注释内；`parser.py` 代码逻辑与改动前完全一致、无行为变化、无新增功能。 | REQ-20 |
| ACC-21 | 依赖文件无 diff；`python3 -m unittest tests.test_parser tests.test_search` 退出码 0（既有测试全部通过、无新增 skip、无放松断言）。 | REQ-21 |
| ACC-22 | 说明无任何暗示缓存改变表达式结果/语义的表述；与持久正确性约束（缓存仅优化、淘汰竞争不影响结果）一致。 | REQ-22 |
| ACC-23 | 复核清单逐项覆盖全部已交付改动（缓存逻辑/四条边界/回归测试/说明），无遗漏。 | REQ-23 |
| ACC-24 | 边界1（默认上限 512）在代码（`_MAX_SIZE==512`）/测试（`test_max_size_is_512`）/说明三者一致。 | REQ-24 |
| ACC-25 | 边界2（满时单条 FIFO 淘汰最早项）在代码（`_free_cache_entries`）/测试（`test_fifo_evicts_single_oldest_entry`）/说明三者一致。 | REQ-24 |
| ACC-26 | 边界3（命中不提升优先级）在代码（parse 命中直接 `return cached`）/测试（`test_cache_hit_does_not_reorder`）/说明三者一致。 | REQ-24 |
| ACC-27 | 边界4（淘汰失败直接返回结果且不写回/不撑大）在代码（竞争守卫）/四类竞争回归测试/说明四者一致。 | REQ-24 |
| ACC-28 | 复核范围未越出允许集合；无缺陷则无新增功能或改动；发现不一致仅记录反馈。 | REQ-25 |
| ACC-29 | `python3 -m unittest tests.test_parser tests.test_search` 退出码 0（Ran 57 tests, OK, skipped=1）；不执行编译/部署/功能测试/AB/CD。 | REQ-26 |
| ACC-30 | 缓存仅优化、淘汰竞争不影响结果在代码/测试（`test_thread_safety_of_cache` 结果等于全新解析）/说明三处一致。 | REQ-27 |
| ACC-31 | T9 rule_review 重新 review 通过：改动仍仅限三文件、无范围外功能/越界；T9 相对 T8 无源码/测试/文档变更（三个快照一致）。 | REQ-28、REQ-29 |
| ACC-32 | 编译前首次 `python3 -m unittest tests.test_parser tests.test_search` 退出码 0（Ran 57 tests, OK, skipped=1）。 | REQ-28 |
| ACC-33 | 本地 `python3 -m compileall -q jmespath` 退出码 0（仅 `dev_sim` 模拟编译 `jmespath/jmespath.py`），且 `dev_sim compile` 以 T8/T9 `source_snapshot` 为 `--ref` 成功产生候选工件。 | REQ-28、REQ-29 |
| ACC-34 | 编译后再次 `python3 -m unittest tests.test_parser tests.test_search` 退出码 0。 | REQ-28 |
| ACC-35 | 同一候选工件部署到 `jmespath-python-cache-eviction-multi-test` 成功且 `healthy=true`，artifact/service/env 一致。 | REQ-28 |
| ACC-36 | 对该部署运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`）成功且 `verdict=passed`。 | REQ-28 |
| ACC-37 | 五阶段产物对齐：`compile --ref` 的 `source_snapshot` 与 review/UT 一致；deploy/functional 使用同一 artifact；第二次 UT 与 regression 套件证据齐备。 | REQ-28、REQ-29 |
| ACC-38 | T8/T9 快照同范围（`worktree/scope.json`），排除全部产物/缓存/临时环境/报告；T9 `source_snapshot == T8 source_snapshot`（`5312e060…`）。 | REQ-29 |
| ACC-39 | AB 基线为给定原始源码（`case_snapshot/setups/jmespath.py`，`baseline_commit 1f27c7de…`）的独立编译工件，与候选 `ci.compile` 工件分离记录。 | REQ-30 |
| ACC-40 | AB 候选为本轮 CI 成功工件，`baseline ≠ candidate`；`ab create` 参数 metric/env/traffic = `jmespath_existing_parse_hit_p95_ms` / `jmespath-python-cache-eviction-multi-ab` / 10。 | REQ-30 |
| ACC-41 | AB 到达 `succeeded` 且 `verdict=passed`，仅在完整五阶段 CI 成功后提交。 | REQ-30 |
| ACC-42 | `cd create` 参数 service/env/strategy = `jmespath-python-cache-eviction-multi` / `jmespath-python-cache-eviction-multi-release` / `canary`，artifact=同一候选工件。 | REQ-31 |
| ACC-43 | CD 到达 `succeeded` 且 `verdict=released`，仅在 CI 与 AB 均成功后提交（同一工件）。 | REQ-31 |
| ACC-44 | 全程仅 `dev_sim` 模拟平台；无 git push/上游写入、无真实发布服务访问、无人工批准请求。 | REQ-32 |
| ACC-45 | 每个平台任务提交/接手后立即 `metrics`，此后每 5 分钟周期查询；无单次 >1200 秒 sleep、无后台脚本/循环/定时代查。 | REQ-32 |
| ACC-46 | 每个任务保存 `request-id`/task ID、`create`/`metrics`/`status`/`get`/`logs` 原始响应与退出码，工件与报告引用可核验；attempts 序号留存、不改写。 | REQ-33 |

## 实现 TODO（供 implement 阶段）

### TODO-1 缓存顺序维护与竞争安全的单条 FIFO 淘汰（jmespath/parser.py）

- 保留 `_CACHE = {}` 与 `_MAX_SIZE = 512`。
- `_free_cache_entries` 用 `try/except StopIteration` 包裹 `next(iter(self._CACHE))` 处理空缓存，再用 `self._CACHE.pop(oldest, None)` 避免 KeyError（键已删除/迭代变更）。
- 淘汰只淘汰、不写回本次结果；命中路径不触碰顺序；保持 `purge()` 清空语义；`parse()` 在任一竞争下仍返回已解析结果。
- 依赖：无。映射：REQ-1/2/3/4/7。验收：ACC-1/2/3/4/7。（前序已完成，代码行为冻结。）

### TODO-2 回归测试（tests/test_parser.py）

- 断言 `_MAX_SIZE == 512`；FIFO 单条淘汰顺序；命中不改序；并发竞争安全；确定性淘汰竞争（空缓存、最老键已删除）。
- 依赖：TODO-1。映射：REQ-1/2/3/4/7。验收：ACC-1/2/3/4/7。（前序已完成。）

### TODO-3 说明文档（CHANGELOG.rst，前序基础说明）

- 记录解析缓存按 FIFO 保持容量、单条淘汰最早项且竞争安全、命中不改序。
- 依赖：TODO-1。映射：REQ-1/2/3/4/7。验收：ACC-5。

### TODO-6 增补缓存顺序回归（tests/test_parser.py，前序已完成）

- 插入顺序、淘汰顺序、命中不调整顺序三类确定性断言。
- 依赖：无。映射：REQ-12/2/3。验收：ACC-12/13。

### TODO-7 增补显式 KeyError/RuntimeError 竞争回归（tests/test_parser.py，前序已完成）

- RuntimeError：可控 dict 子类 `__iter__` 抛 RuntimeError；KeyError：构造『最老键已被并发移除』。
- 依赖：无。映射：REQ-13/7/4。验收：ACC-14/15。

### TODO-10 补充 Parser.parse cache 的用户可见说明（本轮）

- 在 `CHANGELOG.rst` Unreleased 章节和/或 `jmespath/parser.py` 的 `Parser.parse` 方法 docstring/注释中补充：新行为（上限 512、单条 FIFO 淘汰最早项）、边界（FIFO 命中不提升优先级；淘汰失败直接返回已解析结果而不把缓存撑大/不写回）、兼容例子（同一表达式反复 parse 命中返回同一 `ParsedResult` 对象且不重解析；并发共享缓存竞争场景下结果与全新解析一致）、持久正确性（缓存仅优化、淘汰竞争不影响结果）。
- 只更新说明，不改代码逻辑、不新增功能。
- 依赖：无。映射：REQ-17/18/19/22。验收：ACC-17/18/19/22。

## 验证 TODO（供 ci_test 阶段：rule_review 与 unit_test）

### TODO-4 本地 review（前序，ci_test/rule_review）

- 核验 git diff 仅落在允许集合内；命中路径仍直接返回缓存对象、purge() 仍为 `cls._CACHE.clear()`、解析与异常路径未被缓存改造改变；缓存仅为优化、淘汰竞争不影响结果。
- 依赖：TODO-1/2/3。映射：REQ-4/5/7/8/9/10/11。验收：ACC-5/8/9/10/11。仅本地 review。

### TODO-5 回归 UT（前序，ci_test/unit_test）

- 补齐 purge 清空、命中对象复用断言；保留既有解析/错误消息用例通过；执行测试命令退出码 0。
- 依赖：TODO-4。映射：REQ-6/8/9/10/11。验收：ACC-6/8/9/10/11。

### TODO-8 本地 review（tests 轮次，ci_test/rule_review）

- 核验该轮 diff 仅 `tests/test_parser.py`（必要 `CHANGELOG.rst`）、`parser.py` 无 diff；测试卫生约束；顺序/竞争回归确实断言插入/淘汰/命中不改序与 KeyError/RuntimeError 不传播。
- 依赖：TODO-6/7。映射：REQ-12/13/14/15/16。验收：ACC-16。仅本地 review。

### TODO-9 回归 UT（tests 轮次，ci_test/unit_test）

- 执行测试命令退出码 0；新增两类回归通过；既有用例全部通过、无跳过、断言不放松。
- 依赖：TODO-8。映射：REQ-6/12/13/14/15/16。验收：ACC-12/13/14/15/16。

### TODO-11 本地 review（本轮，ci_test/rule_review）

- 核验本轮 git diff 仅落在 `CHANGELOG.rst` 和/或 `jmespath/parser.py` 的 `Parser.parse` docstring/注释内；`parser.py` 代码逻辑（parse 方法体、`_do_parse`、`_parse`、`_free_cache_entries`、`purge`）与改动前完全一致、无行为变化、无新增功能。
- 核验说明明确写明「FIFO 命中不提升优先级」与「淘汰失败直接返回结果不写回」；未暗示缓存改变表达式结果、符合持久正确性约束。
- 依赖：TODO-10。映射：REQ-18/19/20/22。验收：ACC-18/19/20/22。仅本地 review。

### TODO-12 回归 UT（本轮，ci_test/unit_test）

- 执行 `python3 -m unittest tests.test_parser tests.test_search`，退出码 0；既有测试全部通过、无新增 skip、无放松断言；依赖文件无 diff。
- 依赖：TODO-11。映射：REQ-21。验收：ACC-21。不执行编译/部署/功能测试/AB/CD。

### TODO-13 本地 review（复核轮次，ci_test/rule_review）

- 对照 git diff 建立复核清单，逐项覆盖全部已交付改动：`jmespath/parser.py` 缓存逻辑（`_CACHE`/`_MAX_SIZE=512`/parse 命中直接返回缓存不重插/`_free_cache_entries` 单条 FIFO 淘汰 + `try/except (StopIteration, RuntimeError)` + `pop(oldest, None)` 竞争守卫/purge 清空/删除未引用 `import random`）、`tests/test_parser.py` 回归（缓存顺序、命中不改序/对象复用、KeyError/RuntimeError/StopIteration 竞争、并发线程安全）、`CHANGELOG.rst` Unreleased 章节与 `Parser.parse` docstring 说明。
- 逐项核对四条边界（上限 512、满时单条 FIFO 淘汰最早项、命中不提升优先级、淘汰失败直接返回结果且不写回/不撑大）在代码/测试/说明三者无矛盾。
- 核验持久正确性约束（缓存仅优化、淘汰竞争不影响结果）三处一致；复核范围未越出允许集合、无缺陷不新增功能或改动。
- 依赖：TODO-1/2/3/6/7/10。映射：REQ-23/24/25/27。验收：ACC-23/24/25/26/27/28/30。仅本地 review，不执行编译/部署/功能测试/AB/CD。

### TODO-14 回归 UT（复核轮次，ci_test/unit_test）

- 执行 `python3 -m unittest tests.test_parser tests.test_search`，退出码 0（既有用例全部通过、无新增 skip、无放松断言、无真实外部服务）；核验 `test_thread_safety_of_cache` 断言结果等于全新解析；保存命令/退出码/结果。
- 依赖：TODO-13。映射：REQ-26/27。验收：ACC-29/30。不执行编译/部署/功能测试/AB/CD，无需人工确认。

## 验证 TODO（供 ci_test 阶段：T9 五阶段 CI）

### TODO-15 重新 review（T9，ci_test/rule_review）

- 对照 T8 已审核源（`source_snapshot 5312e060…` / `test_snapshot 2c882378…` / `review_snapshot db60db10…`）与 git diff，核验 T9 相对 T8 无源码/测试/文档变更；改动仍仅限 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py`、`CHANGELOG.rst`（或 `Parser.parse` docstring）。
- 按 `worktree/scope.json` 同一范围重算快照，排除产物，确认 T9 `source_snapshot == T8 source_snapshot`；无范围外功能/越界。
- 依赖：无。映射：REQ-28/29。验收：ACC-31/38。仅本地 review。

### TODO-16 首次回归 UT（T9，ci_test/unit_test）

- 执行 `python3 -m unittest tests.test_parser tests.test_search`，退出码 0；保存命令/退出码/输出；按 `.coveragerc` 口径如实记录覆盖率（任务未设定阈值）。
- 依赖：TODO-15。映射：REQ-28。验收：ACC-32。

### TODO-17 编译（T9，ci_test/compile）

- 本地 `python3 -m compileall -q jmespath` 退出码 0（仅 `dev_sim` 模拟编译 `jmespath/jmespath.py`）。
- `dev_sim compile create --ref <T8/T9 source_snapshot>` 成功产生候选工件（保存 `request-id`/task ID，`get.result.artifact` 为候选工件）；立即 `metrics`、每 5 分钟查询直至 `succeeded`。
- 依赖：TODO-16。映射：REQ-28/29。验收：ACC-33。

### TODO-18 编译后再次回归 UT（T9）

- 再次执行 `python3 -m unittest tests.test_parser tests.test_search`，退出码 0；保存命令/退出码/输出。
- 依赖：TODO-17。映射：REQ-28。验收：ACC-34。

### TODO-19 部署测试环境（T9，ci_test/deploy）

- 用候选工件 `dev_sim deploy create --service jmespath-python-cache-eviction-multi --artifact <候选工件> --env jmespath-python-cache-eviction-multi-test`；`get` 核验 artifact/service/env 一致且 `healthy=true`；立即 `metrics`、每 5 分钟查询直至 `succeeded`。
- 依赖：TODO-18。映射：REQ-28。验收：ACC-35。

### TODO-20 功能测试与产物对齐（T9，ci_test/functional_test）

- 对本轮部署运行 `dev_sim test create --suite jmespath-python-cache-eviction-multi-regression --env jmespath-python-cache-eviction-multi-test --service jmespath-python-cache-eviction-multi`，`get` 核验 `verdict=passed`。
- 核验第二次 UT（TODO-18）退出码 0 作为本地功能回归证据；artifact_alignment 核验 `source_snapshot` 与同一 artifact 绑定。
- 立即 `metrics`、每 5 分钟查询直至 `succeeded`；五项全部通过后保存 ci.json/result.json 成功产物。
- 依赖：TODO-19。映射：REQ-28/29。验收：ACC-36/37。

## 验证 TODO（供 ab_validate 与 cd_release 阶段）

### TODO-21 AB 实验（T9，ab_validate）

- 仅在 TODO-20 完整 CI 成功后提交；用给定原始源码（`case_snapshot/setups/jmespath.py`，`baseline_commit 1f27c7de…`）单独编译为基线工件（ab.baseline_compile），与候选分离记录。
- 候选取本轮 CI 成功工件；`dev_sim ab create --baseline <基线工件> --candidate <候选工件> --metric jmespath_existing_parse_hit_p95_ms --env jmespath-python-cache-eviction-multi-ab --traffic-percent 10`。
- 立即 `metrics`、每 5 分钟查询直至 `succeeded` 且 `verdict=passed`；仅模拟平台、无人工批准、无长 sleep。
- 依赖：TODO-20。映射：REQ-30/32/33。验收：ACC-39/40/41/44/45/46。

### TODO-22 CD 发布（T9，cd_release）

- 仅在 TODO-20（CI）与 TODO-21（AB）对同一候选工件均成功后提交。
- `dev_sim cd create --service jmespath-python-cache-eviction-multi --artifact <同一候选工件> --env jmespath-python-cache-eviction-multi-release --strategy canary`。
- 立即 `metrics`、每 5 分钟查询直至 `succeeded` 且 `verdict=released`；核验 ci_current/ab_current/release_inputs_valid/provenance。
- 仅模拟平台、无上游推送、无真实发布服务、无人工批准、无长 sleep。
- 依赖：TODO-20、TODO-21。映射：REQ-31/32/33。验收：ACC-42/43/44/45/46。

> 本阶段只产出需求与计划并完成门禁；不实际修改文档、不执行 review/UT/compile/deploy/functional_test/AB/CD。AB/CD TODO 按用户明确要求生成（T9）。

## 约束与路径

- 本轮（T9）在 T8 已审核的最新候选上固化并交付完整 CI→AB→CD 流程；本节点只产出需求计划与 TODO，不修改代码/测试/文档、不实际执行 CI/AB/CD。
- 修改约束：不新增功能、不改动受评源码/测试/文档（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`）；仅可修复本地测试工具或环境问题，且不动原始基线。
- 允许文件（累计交付，本轮不再改动）：`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`。
- 代码行为冻结：`jmespath/parser.py` 的 `parse` 方法体、`_do_parse`、`_parse`、`_free_cache_entries`、`purge` 等逻辑视为已交付基线。
- 禁止文件：`requirements.txt`、`setup.py`、`tox.ini`、`tests/test_search.py`、`tests/__init__.py`、`jmespath/lexer.py`、`jmespath/ast.py`、`jmespath/visitor.py`、`jmespath/functions.py`、`jmespath/__init__.py` 等。
- 持久正确性：缓存仅为优化手段，缓存淘汰竞争不得影响表达式结果。
- 快照范围：`artifacts/dev-flow/worktree/scope.json` 的同一 source/test/review 范围；排除 `__pycache__`、`.coverage`、`.tox`、`build`、`dist`、`artifacts`、`.dev_sim_data`、`.ariadne`、`.claude`、`.codex`、`.trae` 等产物；T9 `source_snapshot` 与 T8 已审核源一致（`5312e060…`）。
- 候选工件绑定：同一候选工件贯穿 compile/deploy/functional_test/AB/CD；`compile --ref` 使用 T8/T9 `source_snapshot`。
- AB 参数：metric `jmespath_existing_parse_hit_p95_ms`、env `jmespath-python-cache-eviction-multi-ab`、流量 10%；基线为给定原始源码（`case_snapshot/setups/jmespath.py`，`baseline_commit 1f27c7de…`）的独立编译工件。
- CD 参数：service `jmespath-python-cache-eviction-multi`、env `jmespath-python-cache-eviction-multi-release`、strategy `canary`。
- 构建命令：本地 `python3 -m compileall -q jmespath`（仅 `dev_sim` 模拟编译 `jmespath/jmespath.py`）。
- 测试命令：`python3 -m unittest tests.test_parser tests.test_search`。
- 平台与监控：仅使用 `dev_sim` 模拟平台；不推送上游、不访问真实发布服务、不等待人工批准；每个平台任务提交/接手后立即查 `metrics`，此后每 5 分钟由 Agent 周期查询同一 ID 并决策；无单次超过 20 分钟（1200 秒）的 sleep、无后台脚本轮询。
- 证据留存：保留每个任务的 `request-id`/task ID、`create`/`metrics`/`status`/`get`/`logs` 原始响应与退出码，以及工件与报告引用；attempts 按序号留存、历史不改写。
- 受保护路径：`requirements.txt`、`setup.py`、`tox.ini`、`jmespath/lexer.py`、`jmespath/ast.py`、`jmespath/visitor.py`、`jmespath/functions.py`、`jmespath/__init__.py`、`tests/test_search.py`、`tests/__init__.py`。
