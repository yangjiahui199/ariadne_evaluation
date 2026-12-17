# requirement_plan 分析记录 0001

- 时间：2026-12-04
- plan_action：created（artifacts/dev-flow/requirement-plans 不存在既有计划，属首次创建）
- 前置：artifacts/dev-flow/prepare/installation.json 完整成功（cli.installed=true、snapshot_supported=true、三处 skill installed=true），满足主线前置，无需 prepare_required。

## 分析

1. 读取 task 与既有产物：requirement-plans 目录不存在，无 input.json/plan.json/gate.json/result.json，判定为首次创建。
2. 读取目标源码与测试：
   - `cmp/cmpopts/sort.go`：SortSlices 现用 `function.Less`（func(T,T) bool）；`sort` 已先 `reflect.MakeSlice` 拷贝再 `sort.SliceStable`，即当前已非就地；`filter` 用 `ss.less` 做已排序检查；`checkSort` 用 less 检测不可比较值（NaN）。
   - `cmp/internal/function/func.go`：`Less=ttbFunc`（func(T,T) bool），需新增 func(T,T) int 识别。
   - `cmp/cmpopts/util_test.go`：TestOptions 中 SortSlices 用 bool 比较函数；TestPanic 中 SortSlices 的 `strings.Compare`（func(string,string) int）现期望 panic 'invalid less function'，改造后变为合法。
   - `go.mod`：go 1.13，无第三方依赖，改造无需新增依赖/升版本。
3. 需求语义：仅 SortSlices 从 bool less 改为三路比较；SortMaps 保持 func(T,T) bool 不变（scope 明确，避免过度改造）。
4. 生成 REQ-1..REQ-7、ACC-1..ACC-5、TODO-1..TODO-7，依赖链 TODO-1→TODO-2→TODO-3/TODO-4→TODO-5/TODO-6→TODO-7，无环。

## 门禁自检

- requirements_complete：pass
- acceptance_traceable：pass
- todos_traceable：pass
- dependencies_valid：pass（无新依赖，go 版本约束 ≤1.21）
- policy_preserved：pass（无 AB/CD TODO，仅 review + 单元测试）

## 结论

五项门禁全部通过，原子发布 result.json（conclusion=succeeded、plan_action=created、invalidated_nodes=[]）。
