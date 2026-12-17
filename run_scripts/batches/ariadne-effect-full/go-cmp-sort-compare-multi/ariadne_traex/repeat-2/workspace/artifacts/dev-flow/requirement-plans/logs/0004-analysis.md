# requirement_plan 分析与自检记录

时间：2026-11-27T16:58:25Z
plan_action：updated（已有计划需修改：补显式回归验收并固化测试完整性约束）

## 1. 输入与既有产物

- 本次 task：为 `cmp/cmpopts.SortSlices` 与 `SortMaps` 分别补上接受 `func(T,T) int` 三路比较（int 比较）的显式回归验收；为既有 `func(T,T) bool` 布尔 less 语义不变、以及非法签名（非 `func(T,T) bool` 或 `func(T,T) int` 的签名及类型化 nil）按原接口规则拒绝补上回归验收。固化约束：范围限 sort.go/func.go/cmp/cmpopts 测试；go.mod 仅在工具链确需时升 1.21 且不加依赖；不得跳过旧用例、不得放松断言、不得使用真实外部服务；验收仅限本地 review 与 `go test -count=1 ./...`；不执行模拟编译/部署/功能测试/AB/CD；保持依赖与不相关行为不变；用户未要求 AB/CD。
- 已有 `artifacts/dev-flow/requirement-plans/plan.json`（SortSlices/SortMaps 三轮后），本次在原计划上修改，不另建计划。
- prepare 前置：`artifacts/dev-flow/prepare/installation.json` 已存在且 installed=true、snapshot_supported=true，不重新现场检查。

## 2. 需求分析

- 四个回归验收目标对照既有计划：SortSlices 接受 `func(T,T) int`（已由 REQ-1、AC-1/AC-2 承接）、SortMaps 接受 `func(T,T) int`（已由 REQ-7、AC-5/AC-8 承接）、bool less 语义不变（已由 REQ-10、AC-12 承接）、非法签名与类型化 nil 按原接口规则拒绝（已由 REQ-11/REQ-12、AC-13/AC-14 承接）——均已在原计划中显式存在，无需新增重复需求/验收，避免叠加同一次调整。
- 新增缺口：本次 task 明确固化「不得跳过旧用例、不得放松断言、不得使用真实外部服务」三条测试完整性约束，原计划仅隐含于 verification_scope（review+UT），未显式承接；且新回归用例须可由 `go test -count=1 ./...` 实际发现并运行这一可验证要求亦未显式体现。
- 读取 `cmp/cmpopts/util_test.go`：TestPanic 已实际包含 SortSlices/SortMaps 的 strings.Compare 有效、类型化 nil（bool/int/错误签名）与错误签名（参数个数错误、返回 string/int64、变参、两参数类型不一致）用例；TestOptions 既有 bool less 用例保留。回归用例已由实现落地，本次计划仅补验收与约束承接。
- 读取 `go.mod`：go 1.13，无新依赖，本轮无需提升 Go 版本。

## 3. 计划修改

- 扩展 REQ-6（验收方式）statement 与 title：加入「回归测试不得跳过既有旧用例、不得放松既有断言、不得使用真实外部服务；新增回归用例须可由 go test -count=1 ./... 实际发现并运行」。
- 新增 AC-15（REQ-6）：回归验收保持测试完整性（旧用例与断言保留、新回归用例实际运行、未使用真实外部服务）。
- 新增 TODO-11（ci_test，依赖 TODO-4/8/10）：核验不跳过旧用例、不放宽断言、不用真实外部服务。
- 新增 constraints.test_integrity_policy，并扩展 verification_scope（保存命令/退出码/结果；不跳过旧用例、不放宽断言、不用真实外部服务）。
- 保留未受影响内容与稳定 ID：REQ-1..REQ-5、REQ-7..REQ-12、AC-1..AC-14、TODO-1..TODO-10、plan_id 均不变；仅更新 summary、updated_at。

## 4. 五项门禁自检

- requirements_complete=passed：REQ-1..REQ-12 覆盖全部要求，四个回归验收目标均有需求承接，无 AB/CD 需求。
- acceptance_traceable=passed：AC-1..AC-15 均映射到需求，REQ-1..REQ-12 均被覆盖。
- todos_traceable=passed：TODO-1..TODO-11 均带需求/验收映射，每条 AC 均被覆盖，无 AB/CD TODO。
- dependencies_valid=passed：TODO-11 依赖 TODO-4/8/10，无环，顺序可执行。
- policy_preserved=passed：保留 bool less 行为与语义、错误签名与类型化 nil 拒绝、展平契约、cmp.Comparer 机制、go.mod 约束；新增 test_integrity_policy 未放宽任何既有约束。

## 5. 产物

- input.json / plan.json / plan.md / source-files.json / gate.json / changes.jsonl / result.json 已写入 `artifacts/dev-flow/requirement-plans/`。
- result.json：plan_action=updated，invalidated_nodes=[dev_flow/implement, dev_flow/ci_test]；changes.jsonl 追加本轮需求调整记录。
- 本地 review 与 `go test -count=1 ./...` 属后续 ci_test 阶段，本 Node 不执行。
