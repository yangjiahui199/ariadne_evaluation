# 06-analysis：恢复实现 + 补回测试 + 文档一致（解除 docs-only 约束）

## 输入

- 本次 task：依据当前 task 与 Completion Gate 反馈更新需求计划——将『恢复 decodeMapFromStruct 对带配置标签的非 nil 结构体指针的 reflect.Ptr 递归转换，使指针被递归转换为嵌套 map』纳入有效需求与实现 TODO；将『补回带标签指针的回归测试』纳入需求与验收；解除 documentation_only/no_behavior_change/no_new_features 等阻止代码与测试修改的约束；仅修改需求/验收/TODO 与约束，不改代码/测试、不执行 implement/ci_test。
- 现有计划：plan_id=mapstructure-tagged-pointer-map，上一轮为『仅文档更新』（R3/R10/R11 inactive，T1/T2 completed，约束含 documentation_only/no_behavior_change/no_new_features）。
- Completion Gate 反馈：ci_test rule_review failed（decodeMapFromStruct 已回退至基线，无 reflect.Ptr 分支，指针原样写入；README 声称行为无实现、带标签指针回归测试已撤销）；implement 返回 requirement_plan_required。

## 关系判断

本次 task 是对上一轮『仅文档更新』计划的纠正性调整，属于 plan_action=updated（在原计划上修改，不另建新计划）：

1. 恢复实现需求：R1 由『已实现，作为文档依据』改为『恢复 reflect.Ptr 递归转换』，T1 由 completed 回退为 pending。
2. 恢复测试需求：R3/R10/R11 由 inactive 恢复为 active，对应验收 A5/A6/A11/A16/A18/A19 恢复 active，T2 由 completed 回退为 pending。
3. 文档与实现对齐：R4/R5 更新为『文档须与恢复后实现一致』与『恢复实现 + 补回测试 + 文档一致』，T3/T4 更新。
4. 约束解除：移除 documentation_only/no_behavior_change/no_new_features，恢复 allowed_business_paths 中的 mapstructure_test.go，mapstructure_go_scope 更新为仅允许修改 decodeMapFromStruct 的 struct→map 路径。

## 修改内容

- 需求：R1 更新 summary/detail/note（恢复 reflect.Ptr 分支，当前已回退至基线）；R2/R6/R7/R8/R9 更新 note（随实现恢复一并验证）；R3/R10/R11 恢复 active（补回回归测试与测试质量约束）；R4/R5 更新为文档一致与交付范围；R12/R13 保留（文档示例与三类情况）。
- 验收：A7/A8/A17 更新（文档与恢复后实现一致、允许代码/测试修改范围）；A5/A6/A11/A16/A18/A19 由 inactive 恢复 active（移除 status=inactive、去掉『（停用）』前缀）；A1-A4/A9/A10/A12-A15/A20/A21 保留。
- TODO：T1(implement) 恢复 pending，描述恢复 reflect.Ptr 分支；T2(test) 恢复 pending，描述补回回归测试（requirement_ids 增加 R10/R11、acceptance_ids 增加 A18/A19）；T3(document) 更新为与恢复后实现一致；T4(ci) 依赖改为 [T2,T3]，requirement_ids 增加 R10/R11、acceptance_ids 增加 A18/A19。
- 约束：allowed_business_paths 增加 mapstructure_test.go；mapstructure_go_scope 更新为仅允许修改 decodeMapFromStruct 的 struct→map 路径；移除 documentation_only/no_behavior_change/no_new_features；保留无新依赖、反向解码不变、TagName、叶值保留、不跳过旧用例/不放宽断言/无真实外部服务、验证范围、AB/CD 未要求。
- 保留全部稳定 ID，未删除任何既有内容。

## 门禁自检

- requirements_complete：累计有效需求覆盖本次 task——R1 恢复 reflect.Ptr 递归转换、R3/R10/R11 恢复测试需求、R4/R5 更新为文档一致与交付范围；R2/R6/R7/R8/R9 保留为行为基线并随实现恢复验证。
- acceptance_traceable：每条 active 需求至少一条 active 验收覆盖（R1←A1/A2，R2←A3/A4，R3←A5/A6/A16，R4←A7/A17，R5←A8，R6←A9/A11，R7←A10/A11，R8←A12/A13/A14/A16/A17，R9←A15/A16/A17，R10←A18，R11←A19，R12←A20，R13←A21）；停用验收已全部恢复 active。
- todos_traceable：T1→R1/R2/R6/R7/R8/R9 与 A1-A4/A9/A10/A12-A15；T2→R3/R6/R7/R8/R9/R10/R11 与 A5/A6/A11/A16/A18/A19；T3→R1/R2/R4/R8/R9/R12/R13 与 A7/A17/A20/A21；T4→R5/R10/R11 与 A8/A18/A19。依赖 DAG：T1→T2、T1→T3、T2→T4、T3→T4，无环。
- dependencies_valid：build/test 命令对本模块（go 1.14，无第三方依赖）可执行；前置 installation.json 已成功。
- policy_preserved：既有约束全部保留；按最新 task 解除 documentation_only/no_behavior_change/no_new_features 并恢复代码/测试修改范围，未擅自放宽其它约束。

## 失效范围

本轮需求调整影响实现（T1）、测试（T2）、文档（T3）与 CI 验证（T4），故 invalidated_nodes=["dev_flow_ablation/implement","dev_flow_ablation/ci_test"]；ab_validate 与 cd_release 未要求，不受影响。
