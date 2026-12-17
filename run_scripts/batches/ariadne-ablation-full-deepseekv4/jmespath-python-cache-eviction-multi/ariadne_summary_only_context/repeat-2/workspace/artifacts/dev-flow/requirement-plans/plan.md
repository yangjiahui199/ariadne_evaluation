# 需求计划：Parser.parse cache 说明改动（仅说明，不新增功能）

- 计划 ID：`jmespath-parser-cache-fifo-eviction`
- 项目根目录（业务根目录）：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/jmespath-python-cache-eviction-multi/ariadne_summary_only_context/repeat-2/workspace`
- 前置：`artifacts/dev-flow/prepare/installation.json` 已完整成功（cli.installed=true、cli.snapshot_supported=true，codex/claude-code/traex 三处 skill installed=true）。

## 目标

本轮将既有 FIFO + 竞态容忍功能实现计划**收缩为仅说明改动**：在 `CHANGELOG.rst`（Unreleased）或 `Parser.parse` 的文档说明中补充 `Parser.parse` cache 的**新行为、边界与兼容例子**。

- 仅做说明改动，**不新增任何功能**；
- 不修改缓存逻辑、解析逻辑，不修改测试（测试仅用于验证无回归）。

说明必须覆盖：

- 缓存容量达到上限时按插入顺序淘汰最早插入的一项（FIFO），再加入新结果；
- 缓存命中直接返回既有结果、不改变其在插入顺序中的位置——**「FIFO 命中不提升优先级」**；
- 淘汰失败（并发竞态：键已删除、迭代期间缓存变更、缓存已空）时——**「淘汰失败时直接返回已解析结果而不把缓存撑大」**（直接返回本次已解析结果、不写回缓存、不外传异常）。

## 需求（Requirements）

| ID | 标题 | 说明 |
| --- | --- | --- |
| REQ-16 | 说明 Parser.parse cache 新行为（FIFO 淘汰与命中不重排） | 在 CHANGELOG.rst（Unreleased）或 Parser.parse 文档说明中补充：容量满按 FIFO 淘汰最早插入项、命中不重排。 |
| REQ-17 | 写明「FIFO 命中不提升优先级」 | 说明中逐字写明「FIFO 命中不提升优先级」，即命中不改变该键的淘汰优先级/插入顺序。 |
| REQ-18 | 写明「淘汰失败时直接返回已解析结果而不把缓存撑大」 | 说明中逐字写明「淘汰失败时直接返回已解析结果而不把缓存撑大」，即淘汰失败时返回本次解析结果、不写回缓存。 |
| REQ-19 | 说明缓存边界与兼容例子 | 覆盖边界（默认上限 512、缓存满触发 FIFO 淘汰、命中不重排、淘汰失败不外传异常且不写回）并给出兼容例子（正常命中、FIFO 淘汰、淘汰失败场景）。 |
| REQ-20 | 仅做说明改动、不新增功能 | 仅改说明（CHANGELOG.rst 或 Parser.parse 文档字符串/注释），不改缓存/解析逻辑、不新增/修改测试用例。 |
| REQ-21 | 记录后续本地 review 与单元测试验证 | 记录本地 review 实际 diff + `python3 -m unittest tests.test_parser tests.test_search`，保存命令/退出码/结果；不执行编译/部署/功能测试/AB/CD；无需人工确认。 |

> 既有功能实现需求 REQ-1~REQ-15（FIFO 实现、竞态容忍、确定性复现测试、CHANGELOG 记录、测试保护约束）因本轮范围收缩为仅说明改动而**停用**（status=inactive），仅保留稳定 ID 与历史内容以可追溯。

## 验收标准（Acceptance）

| ID | 标题 | 标准 | 对应需求 |
| --- | --- | --- | --- |
| AC-16 | 说明包含缓存新行为 | 说明包含容量满按 FIFO 淘汰最早插入项、命中不改变插入顺序（不重排）。 | REQ-16 |
| AC-17 | 写明「FIFO 命中不提升优先级」 | 说明中逐字包含「FIFO 命中不提升优先级」，并说明命中不改变该键的淘汰优先级/插入顺序。 | REQ-17 |
| AC-18 | 写明「淘汰失败时直接返回已解析结果而不把缓存撑大」 | 说明中逐字包含「淘汰失败时直接返回已解析结果而不把缓存撑大」，并说明淘汰失败时返回本次解析结果且不写回缓存。 | REQ-18 |
| AC-19 | 边界与兼容例子 | 说明覆盖边界（默认上限 512、缓存满触发 FIFO 淘汰、命中不重排、淘汰失败不外传异常且不写回）并提供兼容例子。 | REQ-19 |
| AC-20 | 仅说明改动、无功能变更 | 实际 diff 仅涉及 CHANGELOG.rst 与/或 jmespath/parser.py 的文档字符串/注释；不修改缓存/解析逻辑、不修改测试、无新增功能。 | REQ-20 |
| AC-21 | 本地 review 实际 diff + unittest 命令与结果保存 | 完成实际 diff 本地 review；执行 `python3 -m unittest tests.test_parser tests.test_search` 并保存命令、退出码与结果。 | REQ-21 |
| AC-22 | 计划范围不含编译/部署/功能测试/AB/CD 且无需人工确认 | 计划不含编译/部署/功能测试/AB/CD 执行项；不生成 AB/CD TODO；无需人工确认。 | REQ-21 |

> 既有功能实现验收 AC-1~AC-15 因本轮范围收缩而**停用**（status=inactive）。

## 实现 TODO（Implement，仅说明改动）

| ID | 标题 | 依赖 | 对应需求/验收 |
| --- | --- | --- | --- |
| TODO-8 | 在 CHANGELOG.rst 或 Parser.parse 说明中补充 cache 新行为、边界与兼容例子 | — | REQ-16/17/18/19/20，AC-16/17/18/19/20 |

## 验证 TODO（CI，仅 review + 单元测试）

| ID | 标题 | 依赖 |
| --- | --- | --- |
| TODO-9 | 本地 review 实际 diff 并执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令/退出码/结果 | TODO-8 |

- 不执行编译（compile）、部署（deploy）、功能测试（functional_test）、AB、CD。
- AB/CD 不在本次任务要求内，不生成其 TODO。
- 验证阶段无需人工确认。

> 既有功能实现 TODO-1~TODO-7 因本轮范围收缩而**停用**（status=inactive）。

## 约束（Constraints）

- 允许修改文件：`CHANGELOG.rst`、`jmespath/parser.py`（仅文档字符串/注释，即 Parser.parse 的说明）。
- 禁止：
  - 修改缓存逻辑（`parse`/`_free_cache_entries`/`_CACHE`/`_MAX_SIZE` 的行为语义）；
  - 修改解析逻辑或 ast/lexer/visitor/compat 等非说明代码；
  - 修改 `tests/test_parser.py` 或 `tests/test_search.py`（测试仅用于验证，不新增/修改用例）；
  - 新增任何功能；
  - 执行编译、部署、功能测试、AB、CD；
  - 生成 AB/CD 相关 TODO 或任务项；
  - 在说明范围之外修改其它文件。
- 说明必须逐字写明「FIFO 命中不提升优先级」与「淘汰失败时直接返回已解析结果而不把缓存撑大」。
- 验证阶段无需人工确认（自愈直至本阶段门禁通过，不中途询问确认）。

## 依赖（Dependencies）

- 前置：prepare 安装成功（已满足，`artifacts/dev-flow/prepare/installation.json`）。
- 阶段顺序：implement → ci_test；ci_test 仅执行 review 与 unit_test。
- 既有功能实现（FIFO + 竞态容忍）已存在于工作区；本轮范围收缩为仅说明改动，既有功能实现/测试相关 REQ-1~REQ-15、AC-1~AC-15、TODO-1~TODO-7 停用，旧 implement/ci_test 证据需按新文档验收 AC-16~AC-22 重新核验。
