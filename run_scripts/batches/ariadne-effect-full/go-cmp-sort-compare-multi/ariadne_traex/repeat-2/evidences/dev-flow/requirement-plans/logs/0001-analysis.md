# requirement_plan 分析与自检记录

时间：2026-11-27T14:23:26Z
plan_action：created（无已有 requirement-plans 产物，首次创建）

## 1. 输入与既有产物

- task：扩展 SortSlices 接受 `func(T,T) int` 三路比较，保持稳定与非破坏，兼容 bool less，范围与依赖约束，仅 review+UT 验收。
- `artifacts/dev-flow/requirement-plans/` 此前不存在，判定为首次创建。
- prepare 前置：`artifacts/dev-flow/prepare/installation.json` 显示 cli 与三处 skill installed=true、cli.snapshot_supported=true，前置已通过。

## 2. 需求分析

读取 `cmp/cmpopts/sort.go`：当前 SortSlices 仅接受 `function.Less`（func(T,T) bool）；sliceSorter 已使用 `sort.SliceStable` 与先拷贝再排序的非破坏式实现，满足稳定与非破坏的代码基础，新增三路比较需扩展类型识别与模式判定。
读取 `cmp/internal/function/func.go`：IsType 现无 `func(T,T) int` 分支，需新增。
读取 `cmp/cmpopts/util_test.go`：TestPanic 中 `SortSlices(strings.Compare)` 现断言 panic（func(string,string) int），需随新特性改为有效；`SortMaps(strings.Compare)` panic 用例应保留（SortMaps 不扩展）。
读取 `go.mod`：go 1.13，无新依赖；sort.SliceStable 等所需 API 无需提升 Go 版本，故 go.mod 预期保持不变。

## 3. 五项门禁自检

- requirements_complete=passed：REQ-1..REQ-6 覆盖全部要求，无 AB/CD 需求。
- acceptance_traceable=passed：AC-1..AC-7 均映射到需求并给出可验证方式。
- todos_traceable=passed：TODO-1..6 带需求/验收映射与阶段归属。
- dependencies_valid=passed：依赖无环、顺序与实现/验证一致。
- policy_preserved=passed：保留 bool less 与 SortMaps 语义、go.mod 约束、无新依赖、无 AB/CD。

## 4. 产物

- input.json / plan.json / plan.md / source-files.json / gate.json / result.json 已写入 `artifacts/dev-flow/requirement-plans/`。
- changes.jsonl 不生成（本次为 created，非 updated）。
