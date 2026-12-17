# requirement_plan 更新记录：新增保留解析器原有契约

- 时间：2026-12-05T12:16:55Z
- 结论：修改既有计划（plan_action=updated），五项门禁全部通过。

## 1. 前置核验

- 读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 dev-sim skill installed=true。
- 前置满足，无需返回 prepare_required。

## 2. 现状分析

- 已有计划 `plan.json`（plan_id=jmespath-python-cache-eviction-multi）为 FIFO 有界缓存 + 淘汰竞态处理计划，含 REQ-1..8、AC-1.1..8.6、TODO-1..8。
- `jmespath/parser.py` 已实现 FIFO 单条目淘汰与竞态防护：`parse()` 命中直接 `return cached`（复用同一 `ParsedResult` 实例、不重复解析），`_cache_expression()` 在竞态时跳过写回，`_free_cache_entries()` 规避 StopIteration/KeyError/RuntimeError，`Parser.purge()` 仍为 `cls._CACHE.clear()`。
- `tests/test_parser.py` 已有 FIFO 与三种竞态回归；`TestErrorMessages` 已覆盖非法表达式报错；`test_cache_purge` 已覆盖 purge 清空。尚缺『命中复用同一实例（assertIs）且命中不重复解析』的专项契约回归。
- 本次 task 为在既有计划上固化『保留解析器原有契约』，属“修改”，非复用或首次创建。

## 3. 需求调整

- 新增 REQ-9「保留解析器原有契约（purge / 命中复用 / 合法结果 / 非法报错）」：①purge 清空/重置缓存语义不变；②命中复用同一已解析结果对象且不重复解析；③合法表达式返回正确结果；④非法表达式仍按原方式抛语法错误。
- 新增验收点 AC-9.1~9.6；新增回归 TODO-9（tests/test_parser.py）；更新 review/单测 TODO-4/5 的依赖与验收映射。
- 保留 REQ-1..8、AC-1.1..8.6、TODO-1..8 及稳定 ID；约束（allowed/forbidden paths、dependencies_unchanged、excluded_steps、无 AB/CD）不变；不新增 CHANGELOG TODO（契约保留属非破坏性保证）。

## 4. 五项门禁自检

- requirements_complete：passed —— 9 项需求完整覆盖最新请求与既有 FIFO/竞态需求。
- acceptance_traceable：passed —— 每项需求均有对应验收点，REQ-9 映射 AC-9.1~9.6。
- todos_traceable：passed —— 每个 TODO 均有 requirement_ids 与 acceptance_ids 映射，无孤儿，无 AB/CD TODO。
- dependencies_valid：passed —— TODO-9 依赖 TODO-1/TODO-6，TODO-4 依赖 TODO-1/2/3/6/7/8/9，TODO-5 依赖 TODO-4；无环。
- policy_preserved：passed —— 范围限定三文件；排除模拟编译/部署/功能测试/AB/CD；无需人工确认；不生成 AB/CD TODO；既有需求与稳定 ID 保留。

## 5. 失效声明

- 需求新增使既有实现与 CI 证据需重新验证：invalidated_nodes = [dev_flow_ablation/implement, dev_flow_ablation/ci_test]。
- 本阶段仅产出需求/验收/TODO 门禁通过的计划产物，不执行代码实现、测试运行或下游验证。
