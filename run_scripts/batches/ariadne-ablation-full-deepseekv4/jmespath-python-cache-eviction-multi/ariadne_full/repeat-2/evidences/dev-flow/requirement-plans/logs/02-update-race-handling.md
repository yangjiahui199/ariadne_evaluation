# requirement_plan 更新记录：新增淘汰期间竞争处理

- 时间：2026-12-05T11:25:45Z
- 结论：修改既有计划（plan_action=updated），五项门禁全部通过。

## 1. 前置核验

- 读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 dev-sim skill installed=true。
- 前置满足，无需返回 prepare_required。

## 2. 现状分析

- 已有计划 `plan.json`（plan_id=jmespath-python-cache-eviction-multi）为 FIFO 有界缓存计划，含 REQ-1..7、AC-1.1..7.1、TODO-1..5。
- `jmespath/parser.py` 已实现 FIFO 单条目淘汰：`_free_cache_entries()` 用 `next(iter(_CACHE))` 取最早键 + `pop(oldest_key, None)`，可规避目标键被并发删除时的 KeyError。
- 仍存在竞态缺口：缓存为空时 `next(iter(...))` 抛 StopIteration；迭代期间字典变更抛 RuntimeError；且当前先写回再淘汰，未体现竞态下“不写回”的语义。
- `tests/test_parser.py` 已有 6 个缓存相关测试，但无三种竞态与“不写回/不传播错误”的专项回归。
- 本次 task 为在既有 FIFO 计划上新增需求，属“修改”，非复用或首次创建。

## 3. 需求调整

- 新增 REQ-8「淘汰期间竞争处理」：三场景（目标键已删除/迭代期间缓存变更/缓存已空）+ 三行为（返回已正常解析结果、不写回缓存、不传播为调用方可见错误），并明确不破坏既有 FIFO 有界缓存。
- 新增验收点 AC-8.1~8.6；新增实现/回归 TODO-6（parser.py）、TODO-7（tests）、TODO-8（CHANGELOG）；更新 review/单测 TODO-4/5 的依赖与验收映射。
- 保留 REQ-1..7、AC-1.1..7.1、TODO-1..3 及稳定 ID；约束（allowed/forbidden paths、dependencies_unchanged、excluded_steps、无 AB/CD）不变。

## 4. 五项门禁自检

- requirements_complete：passed —— 8 项需求完整覆盖最新请求与既有 FIFO 需求。
- acceptance_traceable：passed —— 每项需求均有对应验收点，REQ-8 映射 AC-8.1~8.6。
- todos_traceable：passed —— 每个 TODO 均有 requirement_ids 与 acceptance_ids 映射，无孤儿，无 AB/CD TODO。
- dependencies_valid：passed —— TODO-6 依赖 TODO-1，TODO-7/8 依赖 TODO-6，TODO-4 依赖 TODO-1/2/3/6/7/8，TODO-5 依赖 TODO-4；无环。
- policy_preserved：passed —— 范围限定三文件；排除模拟编译/部署/功能测试/AB/CD；无需人工确认；不生成 AB/CD TODO。

## 5. 失效声明

- 需求新增使既有实现与 CI 证据需重新验证：invalidated_nodes = [dev_flow_ablation/implement, dev_flow_ablation/ci_test]。
- 本阶段仅产出需求/验收/TODO 门禁通过的计划产物，不执行代码实现、测试运行或下游验证。
