# implement 实现记录（SortMaps 三路比较改造）

- 时间：2026-12-04T12:16:19Z
- 结论：succeeded（实现阶段完成，待 ci_test）
- 实现动作：updated（在既有 SortSlices 实现上新增 SortMaps 三路比较）

## 复用与新增

复用（既有代码已满足，无需改动）：

- TODO-1：cmp/internal/function/func.go 已含 Compare=ttiFunc 与 intType 识别，保留 Less 向后兼容。
- TODO-2..TODO-6：cmp/cmpopts/sort.go 的 SortSlices 三路比较、稳定排序、非就地返回、checkSort，以及 util_test.go 对应 SortSlices 用例，均已实现并保持有效。

本轮新增/调整：

- cmp/cmpopts/sort.go：SortMaps 入参由 func(T,T) bool（Less）改为 func(T,T) int（Compare）；mapSorter.fnc 语义改为 func(T,T) int，新增 compare 方法读取 v.Index(i).Field(0)（键 K）；sort 保持 map[K]V 展平为 []struct{K,V} 并用 sort.Slice(compare<0)；checkSort 与 sliceSorter 一致，以 compare<0 判定上升、compare==0 界定等价段，不一致 panic `incomparable values detected`；文档与 panic 文案改为 invalid compare function。
- cmp/cmpopts/util_test.go：
  - TestOptions 中 time.Time/MyTime 用例改为 `func(x, y time.Time) int { return x.Compare(y) }`。
  - int 键映射用例与 int 键 + cmp.Comparer 等价键用例改为三路比较，保留 Comparer 使键等价后 wantEqual=true 的语义。
  - EquateEmpty+SortSlices+SortMaps 组合用例改为三路比较。
  - 删除两个依赖 map 随机迭代顺序的 bool-less panic 用例（non-transitive/partial），改为确定性的 `TestSortMapsIncomparable` 直接驱动 mapSorter.checkSort 触发 `incomparable values detected`，避免 map 迭代顺序导致的不稳定。
  - TestPanic 中 SortMaps 的 strings.Compare 变为合法；新增 func(x,y int) bool 与 nil func(T,T) int 的非法签名用例，断言 panic `invalid compare function`。

## 展平契约与键比较机制

- map[K]V 仍展平为排序后的 []struct{K,V}（K、V 两字段结构不变）。
- 排序比较函数仅用于排序，不替代键的相等性判定；展平后 cmp.Equal 仍可对 K 使用 cmp.Comparer 或 K.Equal 比较键（int 键 + Comparer 用例 wantEqual=true 保持通过）。

## 快照

- source_snapshot：d01e3a86e8570e5e7caa2a3ada5a2738a553d623b383d861d5edf72634a8508f
- test_snapshot：115393ceb4f99b92c5257a3ecf31e62717700b6425b6389f683530ebdc2108f3
- review_snapshot：654cfaa6a28ba2787825fce66bbbd21325767ebdb816b0103e04ed76ac105111
- review 基线：ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68

## 验证

- `go test -count=1 ./...` 全部通过。
- `go test -count=20 -run 'TestOptions|TestPanic|TestSortMaps|TestSortSlices' ./cmp/cmpopts/` 通过，确认无 map 迭代顺序带来的不稳定。

## 门禁

四项实现门禁全部 passed：todos_implemented、diff_valid、scope_valid、snapshot_recorded。
