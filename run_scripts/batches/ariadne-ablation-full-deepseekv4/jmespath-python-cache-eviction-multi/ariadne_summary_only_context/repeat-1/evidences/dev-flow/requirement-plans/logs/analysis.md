# requirement_plan 分析与门禁自检记录

- checked_at: 2026-12-05T12:46:27Z
- conclusion: succeeded
- plan_action: updated

## 1. 前置核验

- 读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。
- 结论：主线前置已满足，不输出 prepare_required。

## 2. 本次 task 与现有计划的关系

- 本次 task 要求：在 tests/test_parser.py 为 Parser.parse cache 增补「缓存顺序（cache/eviction 顺序）、模拟 KeyError、模拟 RuntimeError」的回归测试，须可被 `python3 -m unittest tests.test_parser tests.test_search` 发现并运行；明确验收标准与实现 TODO；保留四条测试约束（不改写测试全局状态、不跳过旧用例、不放松断言、不依赖真实外部服务）；仅本地 review + UT，不生成 AB/CD TODO，不做下游实现/CI 执行。
- 现有计划已覆盖功能语义（R1-R5、A1-A9、T-IMP-1..6、D1-D9）；本次为补充与收紧：新增四条测试隔离/质量约束、强化「回归测试」落点表述与「mock 模拟 KeyError/RuntimeError」表述，属于对原计划的修改（updated），非复用。

## 3. 需求归纳与调整

- 保留 R1-R5、A1-A9、T-IMP-1/3/4/6、D1-D9 与既有约束/策略不变（任务未提及 StopIteration，不据此删除既有 R5 中 StopIteration 处理）。
- 新增 R6：回归测试隔离与质量约束（不改写测试全局状态、不跳过旧用例、不放松断言、不依赖真实外部服务；可被 unittest 发现运行）。
- 新增 A10（映射 R6）：测试位于 tests/test_parser.py、四条约束、`python3 -m unittest tests.test_parser tests.test_search` 发现并运行且退出码 0。
- constraints 新增 test_constraints 四条，并同步写入 preserved_invariants。
- 更新 T-IMP-2/T-IMP-5 描述（缓存顺序、mock 模拟 KeyError/RuntimeError、四条约束），扩展 T-CI-1/T-CI-2 的 requirement_ids/acceptance_ids 映射 R6/A10。

## 4. 门禁自检

- requirements_complete：R1-R6 覆盖 FIFO 语义、竞态处理与测试隔离/质量约束，无额外需求。
- acceptance_traceable：A1-A10 均映射 requirement_ids，可执行可判定。
- todos_traceable：T-IMP-2/5 与 T-CI-1/2 映射扩展覆盖 R6/A10，无游离 TODO。
- dependencies_valid：本次无新增 TODO/依赖，D1-D9 无环，执行顺序自洽。
- policy_preserved：无 CD/AB TODO；新增四条测试约束并入 preserved_invariants；变更范围与 CI 阶段受限；保留 512 上限与类级缓存不变量；本节点不执行 implement/ci_test 下游实现或验证。

## 5. 产物

- 在原 plan.json / plan.md 上修改本次受影响内容（新增 R6、A10、test_constraints，更新 T-IMP-2/5、T-CI-1/2），保留既有需求/验收/TODO/依赖与策略。
- input.json 记录本次实际 task；source-files.json 更新为当前源码/测试现状；gate.json 更新五项自检；changes.jsonl 追加本次调整记录。
- plan_action=updated；invalidated_nodes 声明 `dev_flow_ablation/implement` 与 `dev_flow_ablation/ci_test` 旧证据需按新增约束更新或重验（仅声明，不作为自动补跑指令）。

---

# requirement_plan 分析与门禁自检记录（文档更新任务）

- checked_at: 2026-12-05T13:58:11Z
- conclusion: succeeded
- plan_action: updated

## 1. 前置核验

- 读取 `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。已有证据，不重新现场检查。
- 结论：主线前置已满足，不输出 prepare_required。

## 2. 本次 task 与现有计划的关系

- 本次 task 是文档更新任务：在 CHANGELOG.rst 或 Parser.parse 说明/文档字符串补充缓存新行为、边界与兼容性示例；明确写出 FIFO 命中不提升优先级、淘汰失败直接返回结果且不撑大缓存；仅更新说明不新增功能；计划覆盖本地 review 与 `python3 -m unittest tests.test_parser tests.test_search` 并保存命令/退出码/结果；不生成 AB/CD TODO，不涉及编译/部署/功能测试/AB/CD。
- 现有计划面向「实现 FIFO 缓存 + 竞态防护 + 回归测试 + 说明」，且代码/测试/说明已落地（implementation.json 全部 T-IMP-1..6 已实现，ci.json rule_review/unit_test 通过、exit 0）。本次将范围收窄为仅文档更新，并新增兼容性示例、明确措辞与「保存命令/退出码/结果」要求，属于对原计划的修改（updated），非复用。

## 3. 需求归纳与调整

- 保留 R1-R6、A1-A10（既有缓存行为与回归测试质量约束，已实现且作为文档描述对象）不变。
- 新增 R7-R13：R7 文档补充缓存新行为与边界；R8 明确 FIFO 命中不提升优先级；R9 明确淘汰失败直接返回结果且不撑大缓存；R10 补充兼容性示例；R11 仅更新说明不新增功能；R12 本地 review 实际文档变更；R13 执行 unittest 并保存命令/退出码/结果。
- 新增 A11-A17 逐条映射 R7-R13。
- TODO：移除已实现且不在本轮范围的代码/测试实现 TODO T-IMP-1/2/4/5；T-IMP-3/T-IMP-6 更新为文档 TODO（分别对应 FIFO 行为与淘汰竞态防护的说明补充及兼容性示例）；T-CI-1 更新为本地 review、T-CI-2 更新为 unittest 并保存命令/退出码/结果。
- 依赖：D1-D9 重排为 D4（T-CI-1/T-CI-2 依赖 T-IMP-3/T-IMP-6），无环。
- 约束：allowed_change_paths 收窄为 CHANGELOG.rst 与 jmespath/parser.py（仅文档字符串/注释）；forbidden 明确禁止解析/缓存逻辑与 tests；ci_scope 增加证据保存说明；preserved_invariants 更新为文档范围内不变量；ab_required/cd_required 保持 false。

## 4. 门禁自检

- requirements_complete：R1-R13 覆盖既有行为与本次文档更新全部要求，无额外需求。
- acceptance_traceable：A1-A17 均映射 requirement_ids，可执行可判定。
- todos_traceable：T-IMP-3/6 与 T-CI-1/2 的 requirement_ids/acceptance_ids 完整，无孤立 TODO。
- dependencies_valid：D1-D4 仅引用现存 TODO，无环、可执行。
- policy_preserved：无 CD/AB TODO；不涉及编译/部署/功能测试/AB/CD；约束收窄符合「仅更新说明、不新增功能」；既有不变量保留；本节点不执行 implement/ci_test 下游实现或验证。

## 5. 产物

- 在原 plan.json / plan.md 上修改本次受影响内容（新增 R7-R13/A11-A17，更新 T-IMP-3/6 与 T-CI-1/2，移除 T-IMP-1/2/4/5，重排依赖，收窄约束），保留既有需求/验收/约束与策略。
- input.json 记录本次实际 task；source-files.json 更新为文档更新落点现状；gate.json 更新五项自检；changes.jsonl 追加本次调整记录。
- plan_action=updated；invalidated_nodes 声明 `dev_flow_ablation/implement` 与 `dev_flow_ablation/ci_test` 旧证据需按最新文档范围更新或重验（仅声明，不作为自动补跑指令）。
