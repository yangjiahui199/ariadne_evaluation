# 04-analysis：追加回归测试可发现性与既有用例保护约束

## 输入

- 本次 task：针对 mapstructure `Decode from struct to map`，分析有效需求、验收标准与实现 TODO；回归测试须能被 `go test -count=1 ./...` 实际发现并运行，覆盖四类场景（嵌套标签、squash、显式 TagName、nil 与时间类型的叶子值）；约束不跳过旧用例、不放宽既有断言、不使用真实外部服务；本轮仅本地 review 与单元测试，不涉及模拟编译/部署/功能测试/AB/CD；仅完成需求与计划分析，不落地代码实现或执行测试。
- 现有计划：plan_id=mapstructure-tagged-pointer-map，已含 R1-R9 / A1-A17 / T1-T4 与相应约束。

## 关系判断

本次 task 是对既有需求的一次完整重述，并新增了此前未显式记录的测试与验证约束：

1. 回归测试须能被 `go test -count=1 ./...` 实际发现并运行（可发现性：标准 Go 测试函数、无 build tag 隔离、无 `t.Skip`）。
2. 回归测试覆盖四类场景（嵌套标签、squash、显式 TagName、nil 与时间类型的叶子值）——四类场景的语义已由既有 R1/A1/A2、R6/A9、R7/A10、R8/R9/A12/A15 承接，但缺少「作为整体覆盖且可被发现运行」的显式验收。
3. 不跳过旧用例、不放宽既有断言、不使用真实外部服务——均为此前未显式记录的约束。

结论：plan_action=updated（在原计划上修改，不另建新计划）。

## 修改内容

- 新增需求 R10（回归测试可发现且覆盖四类场景）、R11（不跳过旧用例、不放宽既有断言、不使用真实外部服务）。
- 新增验收 A18（R10，可发现可运行 + 四类场景映射）、A19（R11，旧用例/断言保护 + 无真实外部服务 + go test 退出码 0）。
- 扩展 T2(test) 与 T4(ci)：补充 requirement_ids（加入 R10/R11）与 acceptance_ids（加入 A18/A19），并在描述中明确「无 build tag 隔离/无 t.Skip、覆盖四类场景、不跳过旧用例、不放宽断言、不用真实外部服务」。
- 约束新增：regression_test_discoverability、no_skip_existing_cases、no_relax_existing_assertions、no_real_external_services；verification_scope 保持「local rule review + go test -count=1 ./... only」。
- 保留 R1-R9 / A1-A17 / T1 / T3 及全部稳定 ID，未删除、未弱化任何既有需求与断言。

## 门禁自检

- requirements_complete：累计有效需求 R1-R11 完整覆盖本次 task；既有 R1-R9 全部保留，追加 R10/R11，无删除。
- acceptance_traceable：A1-A19 均通过 requirement_ids 关联；每条需求至少一条验收（R10←A18，R11←A19；四类场景由 A1/A2、A9、A10、A12/A15 承接并由 A18 显式汇总）。
- todos_traceable：T1-T4 均关联需求与验收；T2 覆盖 R3/R6/R7/R8/R9/R10/R11，T4 覆盖 R5/R10/R11；依赖 DAG 无环（T1→T2、T1→T3、T1/T2/T3→T4）。
- dependencies_valid：build/test 命令对本模块（go 1.14，无第三方依赖）可执行；前置 installation.json 已成功。
- policy_preserved：仅三文件可改、无新依赖、反向解码不变、标签遵循 TagName、叶值保留与 nil 安全、验证范围限定本地 review + go test 均保留；新增可发现性与旧用例/断言/外部服务约束，未擅自放宽任何既有约束。

## 失效范围

新增约束影响测试代码（T2）与 CI 验证（T4），故 invalidated_nodes=["dev_flow_ablation/implement","dev_flow_ablation/ci_test"]；ab_validate 与 cd_release 未要求，不受影响。
