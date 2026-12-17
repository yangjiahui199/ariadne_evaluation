# 需求与执行计划：jmespath 解析缓存文档更新（FIFO 命中不提升优先级 + 淘汰失败不撑大缓存）

- plan_id: `rp-jmespath-parser-cache-fifo-eviction`
- node_ref: `dev_flow_ablation/requirement_plan`
- plan_action: `updated`
- business_root: `.`
- updated_at: `2026-12-05T13:58:11Z`

## 目标摘要

保留 `jmespath/parser.py` 中已有的有界解析缓存与默认上限 512、满时按 FIFO 逐出最早项、命中不重排以及淘汰竞态容忍的既有行为（已实现、已通过本地 CI）。本轮为**文档更新任务**：在 `CHANGELOG.rst` 或 `Parser.parse` 的说明/文档字符串/注释中补充 `Parser.parse` 缓存的新行为、边界与兼容性示例，明确写出：

- FIFO 命中不提升优先级（命中后不重新插入、不移动条目、不改变逐出顺序）；
- 淘汰失败时直接返回已解析结果且不把缓存撑大（不写回/不重插入缓存、容量不超上限）。

仅更新相关说明，不新增其他功能（不修改解析语法、缓存逻辑或测试逻辑）。验证范围限定本地 review 与 unittest：对实际文档变更做本地 rule_review，并执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令文本、退出码与完整运行结果作为证据。不生成 AB/CD TODO，不涉及编译、部署、功能测试、AB 或 CD。

## 有效需求

| ID | 需求 |
| --- | --- |
| R1 | 保留有界解析缓存与默认上限 512 |
| R2 | 缓存满时按 FIFO 逐出最早插入项（每次仅一个，不批量清空） |
| R3 | 缓存命中不调整条目顺序（FIFO 命中不提升优先级） |
| R4 | 缓存既有语义与兼容性保持（purge、跨实例共享、结果一致性、线程安全） |
| R5 | 淘汰期间并发竞态安全处理（键已删除 / 迭代期间变更 / 缓存为空 → 跳过淘汰、返回正常结果、不写回、异常不传播） |
| R6 | 回归测试隔离与质量约束（不改写测试全局状态、不跳过旧用例、不放松断言、不依赖真实外部服务） |
| R7 | 文档补充缓存新行为与边界（有界 512、FIFO 逐出、命中不重排、竞态容忍） |
| R8 | 明确写出 FIFO 命中不提升优先级 |
| R9 | 明确写出淘汰失败直接返回结果且不撑大缓存 |
| R10 | 补充兼容性示例 |
| R11 | 仅更新说明、不新增其他功能（不改解析/缓存/测试逻辑） |
| R12 | 本地 review 实际文档变更（仅限允许路径、无越界/禁止文件） |
| R13 | 执行 unittest 并保存命令、退出码与结果（退出码 0） |

## 验收标准

| ID | 映射 | 验收点 |
| --- | --- | --- |
| A1 | R1 | `Parser._MAX_SIZE == 512`；≤512 个不同表达式时，每次 parse 返回后缓存长度 ≤512，结果正确 |
| A2 | R2 | 解析 513+ 表达式后，每次 parse 返回后缓存长度 ≤512；FIFO 逐出最早项（foo0 被逐出、foo1 仍在、foo512 在）；满载后每次插入仅移除一个、长度保持 512 |
| A3 | R3 | 命中后 `list(_CACHE.keys())` 顺序与命中前一致，条目不移动 |
| A4 | R1-R4 | 既有缓存测试保持通过，`python3 -m unittest tests.test_parser tests.test_search` 退出码 0 |
| A5 | R5 | 最旧键在 del 前已被并发删除 → 不抛 KeyError，淘汰跳过，parse() 返回正常结果且不写回 |
| A6 | R5 | 取最旧键的迭代期间缓存大小变化 → 不抛 RuntimeError，淘汰跳过，parse() 返回正常结果且不写回 |
| A7 | R5 | 触发淘汰时缓存已为空 → 不抛 StopIteration，淘汰跳过，parse() 返回正常结果且不写回 |
| A8 | R5 | 三类竞态下 KeyError/StopIteration/RuntimeError 均不向 parse() 调用方传播；线程安全测试通过 |
| A9 | R5 | 既有缓存与竞态回归测试保持通过；unittest 退出码 0 |
| A10 | R6 | 回归测试位于 tests/test_parser.py 的 TestParserCaching；不改写测试全局状态、不新增 skip、不放松断言、不依赖真实外部服务；unittest 可发现并运行且退出码 0 |
| A11 | R7 | 文档明确描述缓存新行为与边界（有界 512、FIFO 逐出、命中不重排、竞态容忍） |
| A12 | R8 | 文档明确写出「FIFO 命中不提升优先级」（命中不重新插入/不移动条目/不改变逐出顺序） |
| A13 | R9 | 文档明确写出「淘汰失败时直接返回已解析结果且不把缓存撑大」（不写回/不重插入、容量不超上限） |
| A14 | R10 | 文档包含至少一个兼容性示例，并保持 purge()、跨实例共享等既有语义不变 |
| A15 | R11 | 实际变更仅限 CHANGELOG.rst 与/或 Parser.parse 的说明/文档字符串/注释；git diff 无其它功能改动 |
| A16 | R12 | 本地 review 通过：变更仅落在允许文档路径，无禁止文件与越界改动 |
| A17 | R13 | `python3 -m unittest tests.test_parser tests.test_search` 已执行，命令文本、退出码（0）与完整运行结果已保存为证据 |

## 实现 TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| T-IMP-3 | implement | 在 CHANGELOG.rst 或 Parser.parse 说明补充缓存 FIFO 行为、边界与兼容性示例（明确命中不提升优先级） | - |
| T-IMP-6 | implement | 在 CHANGELOG.rst 或 Parser.parse 说明补充淘汰竞态防护策略（明确淘汰失败直接返回结果且不撑大缓存） | - |

## CI TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| T-CI-1 | ci_test | 对实际文档变更执行本地 review（仅限允许文档路径、无越界/禁止文件、不改逻辑/测试） | T-IMP-3/6 |
| T-CI-2 | ci_test | `python3 -m unittest tests.test_parser tests.test_search`，保存命令文本、退出码与完整运行结果 | T-IMP-3/6 |

不生成 AB/CD TODO；不执行编译、部署、功能测试、AB、CD；requirement_plan 本节点不执行 implement/ci_test 的下游实现或验证。

## 约束

- 允许变更：`CHANGELOG.rst`、`jmespath/parser.py`（仅文档字符串与注释，不修改任何解析/缓存逻辑）。
- 禁止：`jmespath/parser.py` 的解析语法与缓存逻辑（函数体与行为变更）、`tests/test_parser.py` 及 tests 下其它文件、其它源码/测试/构建部署配置。
- CI 阶段：`rule_review` + `unit_test`；`local_build_required=false`、`local_test_required=true`；无覆盖率阈值；需保存命令文本、退出码与完整运行结果。
- 保持不变量：`_MAX_SIZE=512`、类级有界缓存、`purge()` 语义、命中不提升优先级、淘汰失败不撑大缓存、竞态异常不外抛、仅改文档、既有测试保持通过。
- 回归测试约束（既有测试须保持）：不改写测试全局状态；不跳过旧用例；不放松断言；不依赖真实外部服务。

## 失效声明

需求调整（本轮改为仅更新文档）使既有实现与 CI 证据需按最新文档范围重新核验，需由后续 implement / ci_test 更新或重验：`dev_flow_ablation/implement`、`dev_flow_ablation/ci_test`（仅声明，不作为自动补跑指令）。
