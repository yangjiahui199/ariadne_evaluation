# requirement_plan 分析与门禁记录（SortMaps 扩展）

生成时间：2026-12-04T12:51:00Z

## 1. 前置核验

- 读取 `artifacts/dev-flow/prepare/installation.json`：`conclusion=succeeded`，`cli.installed=true`，
  `cli.snapshot_supported=true`，三处 skill（codex/claude-code/traex）`installed=true`。
- 读取 `artifacts/dev-flow/prepare/result.json`：`gate.passed=true`。
- 结论：主线前置已满足，无需返回 prepare_required。

## 2. 现状分析（基于真实代码）

- 已有计划 `plan.json` 为「SortSlices 支持 func(T,T) int」（req-1..req-7），上一轮已完成实现（implement result
  `succeeded`，todo-1..todo-5 implemented）并经 ci_test 通过（rule_review + unit_test passed，覆盖 100%，退出码 0）。
- `cmp/cmpopts/sort.go` 现状：
  - `SortSlices` 已接受 `function.Less || function.Compare`，`sliceSorter` 已含 `isCompare`。
  - `SortMaps` 仍仅接受 `function.Less`；`mapSorter` 无 `isCompare`；`sort` 用 `sort.Slice`（非稳定）；
    `checkSort` 要求严格 `less(i-1, i)`（total order）；`less` 仅返回 `out.Bool()`。
- `cmp/internal/function/func.go` 现状：已含 `intType`、`ttiFunc`、导出 `Compare` 与 `IsType` 的 ttiFunc 分支；
  SortMaps 直接复用，预计无需再次改动。
- `cmp/cmpopts/util_test.go` 现状：
  - TestOptions(L72) 含 SortMaps bool 用例：time.Time（Time.Equal）、MyTime 可赋值性、Comparer 组合、
    非传递 bool panic、partial bool panic、EquateEmpty+SortSlices+SortMaps 组合。
  - TestPanic(L1206) L1277-1281：`SortMaps(strings.Compare)` 现期望 panic「invalid less function」，本次需改为合法；
    L1282-1287：`SortMaps(nil)` 期望 panic，保留。
- `go.mod`：`go 1.13`；SortMaps 扩展仅用 reflect 与 sort 标准库既有能力，无需升级、无需新增依赖。

## 3. 需求与约束决策

- 本次 task 是 SortSlices 扩展的后续需求：将「与 SortSlices 相同的比较约定」扩展到 SortMaps。
- 判定为 **修改原计划**（plan_action=updated），而非复用或新建：req-7「SortMaps 仅接受 func(T,T) bool」被推翻，
  需停用并新增 SortMaps 扩展需求；SortSlices 需求 req-1..req-6 不受影响，保留其稳定 ID 与完成记录。
- 三路比较语义：负=前键在前（升序）；零=相等并保持相对顺序（stable）；正=前键在后。
- 展平契约不变：仍为 `[]struct{K, V}`，key/value 原样存放；int 比较仅改变比较器/排序，不改变展平结构，
  从而保留 `cmp.Comparer`/`K.Equal` 对键的适用性。
- 非法函数类型（非 Less 且非 Compare、变参、nil）仍 panic「invalid less function」。
- 验证范围仍仅 rule_review + unit_test；compile/deploy/functional/AB/CD 不执行；AB/CD 不生成 TODO。
- go.mod 不修改；仅工具链确需时才允许 1.21，且不新增依赖。

## 4. 门禁自检

- requirements_complete：通过（req-1..req-6 保留 + req-8..req-12 新增，req-7 停用，覆盖 task 全部要点）。
- acceptance_traceable：通过（acc-10..acc-16 映射 req-8..req-12；acc-1..acc-7、acc-9 保留；acc-8 停用）。
- todos_traceable：通过（todo-7..todo-10 implement + todo-11 ci_test，映射 req/acc/文件/依赖；todo-1..todo-6 保留）。
- dependencies_valid：通过（prepare 已满足；implement→ci_test；AB/CD 未启用）。
- policy_preserved：通过（allowed_files 限定、展平契约禁止变更、go.mod 不修改、仅 review+UT、无 AB/CD、无需人工确认）。

五项全部 passed，plan_action=updated；invalidated_nodes=[implement, ci_test]（旧实现/CI 证据仅覆盖 SortSlices，SortMaps 扩展使其不完整）。

## 5. 复用核验（2026-12-04T13:52:41Z）

- 本次 task 为完整原始需求（SortSlices + SortMaps + func.go 的 func(T,T) int 三路比较），是已累计需求的并集重述。
- 核验现有 plan.json：req-1..req-6 已覆盖 SortSlices 与 func.go 扩展，req-8..req-12 已覆盖 SortMaps 扩展，
  req-7 已停用；全部约束（allowed_files、go.mod 不修改、仅 rule_review+unit_test、无 AB/CD）与本次 task 一致。
- 本次 task 明确点名的「类型化 nil 函数」已由 req-6/req-12 的「nil 函数输入 panic」覆盖，且实现保留 `vf.IsNil()`
  校验，util_test.go 存在 `func(_, _ int) bool` 的 nil 用例（SortSlices 与 SortMaps 各一），验收可追溯。
- 结论：现有计划完整满足当前意图，无需求/约束调整 → 复用（plan_action=reused），不修改 requirements/acceptance/TODO；
  invalidated_nodes 置空。input.json 更新为本次实际 task（不替代累计有效需求）。

## 6. 回归测试任务更新核验（2026-12-04T15:29:00Z）

- 本次 task 把交付重心落定为回归测试：为 SortSlices 与 SortMaps 各新增可被 `go test -count=1 ./...`
  自动发现并运行的回归测试，验证两者均接受 `func(T,T) int`、旧 `func(T,T) bool` 向后兼容、非法签名仍 panic；
  并新增约束：不得跳过旧用例、不得放松既有断言、不得使用真实外部服务。
- 现状核验（真实代码）：
  - `cmp/cmpopts/sort.go`：SortSlices 与 SortMaps 均已接受 `function.Less || function.Compare`，
    均含 `isCompare` 分支、`sort.SliceStable`、`checkSort` 按 bool/int 分支。
  - `cmp/internal/function/func.go`：已含 `Compare`/`ttiFunc`/`intType`，无需改动。
  - `cmp/cmpopts/util_test.go`：已含 TestOptions 的 SortSlices/SortMaps int 三路比较用例、
    TestSortSlicesPreservesInput、TestSortMapsCompareStable、TestPanic 的 int 合法/非 bool-int 返回/错误元数/nil panic 用例。
  - `go test -count=1 ./...` 本地真实执行：cmp、cmp/cmpopts、cmp/internal/diff、cmp/internal/function、cmp/internal/value 均 ok，退出码 0。
- 与现有计划差异：现有 `verification_scope.test_command` 为 `go test ./cmp/cmpopts`，且未显式记录
  「不跳过旧用例/不放宽断言/不使用真实外部服务」约束；本次为约束调整 → 判定 **修改原计划**（plan_action=updated）。
- 调整内容：新增 req-13（回归测试可由 `go test -count=1 ./...` 自动发现并运行）与 acc-17；
  `verification_scope.test_command` 改为 `go test -count=1 ./...` 并新增 `test_discipline`（skip_existing_cases=false、
  relax_assertions=false、use_external_services=false）；forbidden_changes 增加「不得跳过/删除旧用例、不得放松/删除断言、
  不得使用真实外部服务」；todo-6/todo-11 同步改用 `go test -count=1 ./...` 并纳入 req-13/acc-17。
- 门禁自检：五项全部 passed。requirements_complete（req-13 追加）；acceptance_traceable（acc-17→req-13）；
  todos_traceable（req-13/acc-17 映射到 todo-6/todo-11，无遗漏）；dependencies_valid（prepare 已满足、test_command 纯本地）；
  policy_preserved（allowed_files 限定、禁止跳过/放宽/外部服务、仅 review+UT、无 AB/CD）。
- 结论：plan_action=updated；invalidated_nodes=[implement, ci_test]（test_command 与约束调整使旧 CI 证据需重验）。

## 7. CI/AB/CD 管道任务更新核验（2026-12-04T19:22:03Z）

- 本次 task 把需求重心切换为 CI/AB/CD 管道任务：CI（依次 `go test -count=1 ./...`、`go build ./...`、
  `go test -count=1 ./...`；仅通过 dev_sim 模拟编译 google/go-cmp；部署候选工件到测试环境
  go-cmp-sort-compare-multi-test 并就绪后运行 go-cmp-sort-compare-multi-regression 回归套件，服务
  go-cmp-sort-compare-multi）；AB（原始源码单独工件作基线，metric=cmpopts_existing_sort_p95_ms、
  env=go-cmp-sort-compare-multi-ab、流量 10%）；CD（服务 go-cmp-sort-compare-multi、环境
  go-cmp-sort-compare-multi-release、策略 canary）；用户明确要求 AB 与 CD。
- 保留约束：不新增功能、不改动受评源码/测试/文档与原始基线；快照按相同源码范围并排除编译产物/缓存/
  临时测试环境/报告；仅用模拟平台、周期查询监控（不用单次超 20 分钟 sleep）、保留提交/观测/工件证据。
- 现状核验（真实代码与产物）：
  - 工作区源码为原始基线（sort.go 仅接受 func(T,T) bool、func.go 无 Compare、go.mod 为 go 1.13），
    git status 无业务文件改动。
  - 现有 plan.json 为「GoDoc 文档补充」计划，verification_scope 仅 rule_review+unit_test，无 AB/CD，
    与本次 CI/AB/CD 管道要求不符 → 判定 **修改原计划**（plan_action=updated）。
  - 前置 prepare 已满足（installation.json：cli.snapshot_supported=true、三处 skill installed=true）。
- 调整内容：停用实现类需求 req-1..req-19、验收 acc-1..acc-23、TODO todo-1..todo-14；新增
  req-20..req-28、acc-24..acc-32、todo-15..todo-18；verification_scope 改为五阶段 CI 并启用
  AB/CD，固化 compile/deploy/test/ab/cd 参数、本地命令序列、每 5 分钟监控与快照排除项。
- 门禁自检：五项全部 passed。requirements_complete（req-20..28 覆盖 CI/AB/CD/约束全部要点）；
  acceptance_traceable（acc-24..32 → req-20..28）；todos_traceable（todo-15→req-26、todo-16→
  req-20..23+27+28、todo-17→req-24、todo-18→req-25，依赖链 todo-15→16→17→18 完整）；
  dependencies_valid（prepare 满足；implement→ci_test→ab_validate→cd_release；go.mod 不修改；
  平台参数可解析）；policy_preserved（allowed_files 为空、禁止改动源码/测试/文档/基线、快照排除项、
  仅模拟平台、周期监控、证据保留）。
- 结论：plan_action=updated；invalidated_nodes=[implement, ci_test, ab_validate, cd_release]
  （旧实现/CI 为文档改动口径，且无 AB/CD 证据，均需按新计划重验或新执行）。
