# requirement_plan 分析与自检记录（保护旧 less 与输入校验）

## 输入与前置

- task 为后续增量请求：在已落地的 SortSlices/SortMaps 三路比较基础上，保证现有 func(T,T) bool 调用方不受影响，且错误签名与类型化 nil 函数仍按原接口规则拒绝、不被新接口放宽。
- 既有产物存在：input.json/plan.json/plan.md/gate.json/result.json/source-files.json 齐全，plan.json 为 SortSlices+SortMaps 三路扩展（plan_action=updated），门禁通过。
- 安装前置满足：artifacts/dev-flow/prepare/installation.json 完整成功，cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。复用，不现场重查。

## 与既有需求的关系（判定为修改，非复用/首次创建）

- 当前 task 新增输入校验约束：错误签名与类型化 nil 函数仍按原接口规则拒绝、不被新增三路接口放宽。既有计划仅在 ACC-6（SortSlices 非法签名）与 ACC-13（SortMaps 非法签名 + 笼统的 nil 比较器）部分覆盖，未显式覆盖 SortSlices 类型化 nil，也未把该拒绝规则作为独立需求约束。既有计划不完整满足当前意图，需在原计划上修改。
- SortSlices/SortMaps 三路比较、负/零/正语义、稳定、不改原输入、bool 兼容等既有需求与已完成 TODO 不受影响，保留稳定 ID 与完成记录。

## 需求分析

- 现状（代码）：sort.go 中 SortSlices 与 SortMaps 三路均已实现；两者 switch 接受 function.Less3/Less，随后 vf.IsNil() 校验类型化 nil 并 panic，错误签名落入 default panic；三路 less 按 Int()<0，sort 用 SliceStable，三路跳过 checkSort。func.go 已含 Less3/ttiFunc/intType。util_test.go 已含 TestSortSlicesThreeWay、TestSortMapsThreeWay，且 TestPanic 已覆盖 SortSlices/SortMaps 的错误签名与两种签名类型化 nil panic。implementation.json 记录 TODO-IMPL-6/IMPL-7 已 implemented（含 nil 三路 func 覆盖）。
- 目标：将“错误签名与类型化 nil 函数仍按原接口规则拒绝、不被新接口放宽”作为显式需求与约束，落实到验收与 TODO 追溯。
- 调整项：
  - 新增 REQ-10（错误签名与类型化 nil 函数仍按原接口规则拒绝，不被新接口放宽）。
  - 更新 ACC-6/ACC-13：显式纳入 (func(T,T) bool)(nil) 与 (func(T,T) int)(nil) 的 panic 覆盖，并映射 REQ-10。
  - 更新 TODO-IMPL-5/IMPL-7 detail 与 requirement_ids（补类型化 nil、补 REQ-10）；依据 implementation.json 将 TODO-IMPL-6/IMPL-7 状态同步为 completed。
  - preserve_unchanged 增加“错误签名与类型化 nil 函数的拒绝规则”保持项。
  - invalidated_nodes：旧 implement/ci_test 证据未显式引用 REQ-10，需重新验证；声明 [implement, ci_test]。

## 门禁自检（五项，均通过）

1. requirements_complete：pass。REQ-1..REQ-10 覆盖任务全部语义与约束（三路比较语义、bool 兼容、输入校验、范围、go.mod、仅 review+UT）。
2. acceptance_traceable：pass。ACC-1..ACC-13 均映射到 requirement_ids，REQ-10 由 ACC-6/ACC-13 覆盖，每条需求有验收覆盖。
3. todos_traceable：pass。9 条 TODO 带 stage/requirement_ids/acceptance_ids/depends_on/completion_criteria；仅 implement + ci_test(review+UT)，无 AB/CD TODO。
4. dependencies_valid：pass。依赖链无环（IMPL-6→IMPL-7→CI），已完成 SortSlices/SortMaps TODO 依赖已满足，无外部新增依赖。
5. policy_preserved：pass。范围、go.mod、展平契约、cmp.Comparer 键比较机制、错误签名与类型化 nil 拒绝规则、无 AB/CD 推断均保持。

## 结论

在原计划上修改（plan_action=updated），追加输入校验约束（REQ-10）并同步 SortMaps TODO 完成状态；保留 SortSlices/SortMaps 未受影响内容与稳定 ID；invalidated_nodes=[implement, ci_test]。无失败、无自愈修正。

---

# requirement_plan 分析与自检记录（自动化回归测试要求：可发现可运行 + 不跳过/不放宽/不用外部服务）

## 输入与前置

- task 为后续增量请求：为 SortSlices/SortMaps 补上可由 `go test -count=1 ./...` 实际发现并运行的自动化回归（接受 func(T,T) int、旧 func(T,T) bool less 行为不变、非法签名与类型化 nil 仍按原规则拒绝）；不跳过旧用例、不放宽既有断言、不使用真实外部服务；改动仅限 cmp/cmpopts 相关测试（必要时 sort.go/func.go）；go.mod 最多升 1.21 且不加依赖；保留负值=小于、零稳定、不就地改输入、map 键形成全序；不生成 AB/CD TODO；本 Node 仅做需求计划与门禁自检。
- 既有产物存在且门禁通过；安装前置满足（installation.json 完整成功），复用不现场重查。

## 与既有需求的关系（判定为修改，非复用/首次创建）

- 当前 task 新增：回归测试可发现可运行约束（REQ-11/ACC-14）、改动范围调整为测试为主（REQ-6）、map 键形成全序显式化（REQ-9/ACC-9）。既有计划未显式覆盖“回归必须可由 go test -count=1 ./... 发现并运行、不跳过旧用例、不放宽既有断言、不使用真实外部服务”，故需修改。
- 既有三路比较语义、bool 兼容、错误签名与类型化 nil 拒绝、展平契约等需求与已完成实现 TODO 保留稳定 ID。

## 需求分析

- 现状（代码/测试）：sort.go/func.go 三路比较已实现；util_test.go 已有 TestSortSlicesThreeWay、TestSortMapsThreeWay、TestOptions（SortSlices/SortMaps 三路与 bool 用例）、TestPanic（非法签名与两种签名类型化 nil panic 覆盖），均为标准 Go 测试、无 t.Skip、无 build tag、无外部服务。
- 调整项：
  - 新增 REQ-11 与 ACC-14（回归可发现可运行、不跳过旧用例、不放宽既有断言、不使用真实外部服务）。
  - REQ-6 调整为改动仅限 cmp/cmpopts 相关测试（必要时 sort.go/func.go）。
  - REQ-9/ACC-9 显式补充 map 键形成全序。
  - constraints 新增 scope_note 与 regression_test_policy，preserve_unchanged 增加全序与既有 bool 用例/断言保持项。
  - TODO-IMPL-5/IMPL-7 映射 REQ-11/ACC-14 并由 completed 改为 pending（待重新验证）；TODO-CI-1/CI-2 补充回归可发现可运行核对。
  - invalidated_nodes=[implement, ci_test]。

## 门禁自检（五项，均通过）

1. requirements_complete：pass。REQ-1..REQ-11 覆盖任务全部语义与约束。
2. acceptance_traceable：pass。ACC-1..ACC-14 均映射 requirement_ids，REQ-11 由 ACC-14 覆盖，每条需求有验收覆盖。
3. todos_traceable：pass。10 条 TODO 带完整追溯字段，仅 implement + ci_test(review+UT)，无 AB/CD TODO。
4. dependencies_valid：pass。依赖链无环，构建/测试命令 go test -count=1 ./...，无外部新增依赖。
5. policy_preserved：pass。范围、go.mod、展平契约、全序、cmp.Comparer 键比较机制、错误签名与类型化 nil 拒绝规则、回归可发现可运行、不跳过/不放宽/不用外部服务、无 AB/CD 推断均保持。

## 结论

在原计划上修改（plan_action=updated），新增回归测试可发现可运行约束（REQ-11/ACC-14）并同步调整范围与全序措辞；TODO-IMPL-5/IMPL-7 置为 pending 待重新验证；invalidated_nodes=[implement, ci_test]。无失败、无自愈修正。

---

# requirement_plan 分析与自检记录（公开 GoDoc 文档更新：新行为/边界/兼容示例）

## 输入与前置

- task 为后续增量请求：在 cmp/cmpopts/sort.go 的 SortSlices/SortMaps 公开 GoDoc 补充并确保正确覆盖两种签名、int 模式负值表示小于（不保证恰好 -1）、比较返回 0 保持稳定、map 键全序与展平契约/cmp.Comparer 键比较机制、旧 bool 调用方兼容、错误签名与类型化 nil 拒绝；仅更新说明不新增功能；改动仅限 sort.go（必要时 func.go 与相关测试）；go.mod 最多升 1.21 且不加依赖；完成后本地 review + go test；本 Node 仅做需求计划，不修改代码、不执行测试。
- 既有产物存在且门禁通过；安装前置满足（installation.json 完整成功），复用不现场重查。

## 与既有需求的关系（判定为修改，非复用/首次创建）

- 当前 task 新增公开 GoDoc 文档更新需求：既有计划（REQ-1..REQ-11）聚焦三路实现语义、输入校验与回归测试，未把「公开 GoDoc 说明新行为、边界与兼容示例」作为独立需求与验收/TODO 追溯，故需在原计划上修改。
- 既有三路比较语义、bool 兼容、输入校验、展平契约、回归可发现可运行等需求与已完成 TODO 保留稳定 ID。

## 需求分析

- 现状（代码/文档）：sort.go 公开 GoDoc 已含两种签名与负/零/正、稳定、不改原输入说明，但缺「负值不保证恰好 -1」、map 键须形成全序、错误签名与类型化 nil 拒绝，以及旧 bool 与新 int 调用方兼容示例。
- 调整项：
  - 新增 REQ-12（公开 GoDoc 更新：两种签名、负值 <0 不保证 -1、0 稳定、map 键全序与展平契约/cmp.Comparer 键比较机制、bool 兼容、错误签名与类型化 nil 拒绝；仅更新说明不新增功能）。
  - 新增 ACC-15（SortSlices GoDoc）、ACC-16（SortMaps GoDoc）、ACC-17（兼容示例与错误签名/类型化 nil 拒绝、范围与 go.mod 约束）。
  - 新增 TODO-IMPL-8（implement 阶段：更新 SortSlices/SortMaps 公开 GoDoc 说明与兼容示例），并更新 TODO-CI-1（纳入 GoDoc review、映射 ACC-15/16/17）与 TODO-CI-2（依赖追加 TODO-IMPL-8）。
  - constraints 新增 documentation 说明项并更新 scope_note/preserve_unchanged。
  - invalidated_nodes=[implement, ci_test]。

## 门禁自检（五项，均通过）

1. requirements_complete：pass。REQ-1..REQ-12 覆盖任务全部语义与约束（含公开 GoDoc 更新）。
2. acceptance_traceable：pass。ACC-1..ACC-17 均映射 requirement_ids，REQ-12 由 ACC-15/16/17 覆盖，每条需求有验收覆盖。
3. todos_traceable：pass。11 条 TODO 带完整追溯字段，仅 implement + ci_test(review+UT)，无 AB/CD TODO。
4. dependencies_valid：pass。依赖链无环，CI-1/CI-2 依赖 IMPL-7 与 IMPL-8；构建/测试命令 go test -count=1 ./...；无外部新增依赖。
5. policy_preserved：pass。范围、go.mod、展平契约与全序、cmp.Comparer 键比较机制、错误签名与类型化 nil 拒绝规则、回归可发现可运行、仅更新说明不新增功能、无 AB/CD 推断均保持。

## 结论

在原计划上修改（plan_action=updated），新增公开 GoDoc 文档更新需求（REQ-12/ACC-15/16/17）与 TODO-IMPL-8，并更新 CI TODO；invalidated_nodes=[implement, ci_test]。无失败、无自愈修正。
