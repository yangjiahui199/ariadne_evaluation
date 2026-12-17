# requirement_plan 分析与自检记录

时间：2026-11-27T16:05:00Z
plan_action：updated（已有计划需修改：新增保护旧 less 与输入校验）

## 1. 输入与既有产物

- 本次 task：保护旧 less 与输入校验——现有 `func(T,T) bool` 布尔 less 调用方不受影响、语义不变；错误签名（非 `func(T,T) bool` 或 `func(T,T) int`）与类型化 nil 函数仍按原接口规则拒绝；范围与 go.mod 约束不变；不生成 AB/CD TODO。
- 已有 `artifacts/dev-flow/requirement-plans/plan.json`（SortSlices 与 SortMaps 两轮后），本次在原计划上修改，不另建计划。
- prepare 前置：`artifacts/dev-flow/prepare/installation.json` 已存在且 installed=true、snapshot_supported=true，不重新现场检查。

## 2. 需求分析

- 读取 `cmp/cmpopts/sort.go`：`SortSlices` 与 `SortMaps` 均已接受 `function.Less`（func(T,T) bool）与 `function.Compare`（func(T,T) int）；输入校验为 `(!compare && !IsType(vt, Less)) || vf.IsNil()` 时 panic `invalid less function`。该逻辑已保持原接口规则：bool less 语义不变、错误签名与类型化 nil 拒绝；本轮预期无需改代码，仅需在计划中固化该兼容与输入校验边界并补齐对应测试。
- 读取 `cmp/internal/function/func.go`：`Less=ttbFunc` 要求两入参同类型且返回 bool，`Compare=ttiFunc` 要求两入参同类型且返回 int，均拒绝变参与其它形状；已正确区分两种合法签名并拒绝错误签名，本轮预期无需改动。
- 读取 `cmp/cmpopts/util_test.go`：TestPanic 已覆盖 SortSlices/SortMaps 的类型化 nil（`(func(_,_ int) bool)(nil)`、`(func(_,_ int) int)(nil)`）与部分错误签名（参数个数错误、返回 string、变参）；缺少两参数类型不一致（`func(int,string) bool`、`func(int,int64) int`）与返回类型非 bool/int（`func(int,int) int64`）的显式用例。
- 读取 `go.mod`：go 1.13，无新依赖；本轮仅核验与测试，无需提升 Go 版本，go.mod 预期保持不变。

## 3. 计划修改

- 新增 REQ-10（bool less 调用方不受影响、语义不变）、REQ-11（错误签名仍按原接口规则拒绝）、REQ-12（类型化 nil 函数仍按原接口规则拒绝）。
- 新增 AC-12（bool less 语义不变回归）、AC-13（错误签名含 T≠U 与非 bool/int 返回）、AC-14（类型化 nil）。
- 新增 TODO-9（sort.go 输入校验与 bool less 路径核验，func.go 无需改动）、TODO-10（补充错误签名/类型化 nil/bool less 语义不变测试）；更新 TODO-5/TODO-6 依赖以包含 TODO-9/TODO-10。
- 保留未受影响内容与稳定 ID：REQ-1..REQ-9、AC-1..AC-11、TODO-1..TODO-8、constraints、plan_id 均不变；仅更新 summary、updated_at 与 constraints.behavior_policy（补充错误签名与类型化 nil 拒绝的表述）。

## 4. 五项门禁自检

- requirements_complete=passed：REQ-1..REQ-12 覆盖 SortSlices/SortMaps 三路比较、bool less 兼容、范围/依赖/验收约束，以及本轮保护旧 less 与输入校验三项，无 AB/CD 需求。
- acceptance_traceable=passed：AC-1..AC-14 均映射到需求，REQ-1..REQ-12 均被覆盖。
- todos_traceable=passed：TODO-1..TODO-10 均带需求/验收映射，每条 AC 均被覆盖，无 AB/CD TODO。
- dependencies_valid=passed：依赖无环，ci_test TODO 依赖全部实现 TODO，顺序可执行。
- policy_preserved=passed：保留 bool less 行为与语义、错误签名与类型化 nil 拒绝、展平契约、cmp.Comparer 机制、go.mod 约束；范围与验收范围未放宽。

## 5. 产物

- input.json / plan.json / plan.md / source-files.json / gate.json / changes.jsonl / result.json 已写入 `artifacts/dev-flow/requirement-plans/`。
- result.json：plan_action=updated，invalidated_nodes=[dev_flow/implement, dev_flow/ci_test]；changes.jsonl 追加本轮需求调整记录。
- 本地 review 与 `go test -count=1 ./...` 属后续 ci_test 阶段，本 Node 不执行。
