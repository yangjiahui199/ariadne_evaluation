# implement 实现记录（SortSlices/SortMaps 双签名兼容改造）

- 时间：2026-12-04T13:19:40Z
- 结论：succeeded（实现阶段完成，待 ci_test）
- 实现动作：updated（在既有三路比较实现上恢复 func(T,T) bool 旧 less 向后兼容并保留 func(T,T) int 三路比较）

## 复用与新增

复用（既有代码已满足，无需改动）：

- TODO-1：cmp/internal/function/func.go 已含 intType、ttiFunc、导出 Compare 与 Less 常量，IsType 含 ttiFunc 分支；Less 用于双签名校验与向后兼容。
- cmp/internal/function/func_test.go：已含 Compare/Less 识别用例（TestIsType），无需改动。
- TestSortSlicesStable / TestSortSlicesNotInPlace：覆盖稳定排序与非就地返回，复用不改。

本轮新增/调整：

- cmp/cmpopts/sort.go：
  - SortSlices/SortMaps 参数校验改为 `(!function.IsType(vf.Type(), function.Less) && !function.IsType(vf.Type(), function.Compare)) || vf.IsNil()`，panic 文案统一为 `invalid less or compare function`。
  - sliceSorter/mapSorter.fnc 语义改为 `func(T,T) bool` 或 `func(T,T) int`，新增 `less(v,i,j) bool` 方法按返回值 Kind 分派（Bool→Bool()，否则 Int()<0）。
  - SortSlices 保持 sort.SliceStable（稳定）与 reflect.MakeSlice 拷贝（非就地），filter 的 SliceIsSorted 改用 ss.less；checkSort 恢复原 less 语义（等价段 `ss.less(v,start,i-1)||ss.less(v,i-1,start)`）。
  - SortMaps 保持展平契约 map[K]V → 排序后的 []struct{K,V}，sort 用 sort.Slice（不稳定）并按键 K（v.Index(i).Field(0)）排序；checkSort 恢复 `partial order detected` 全序语义。
  - 文档注释说明 less 与 compare 两种形式及其确定性/反自反或非对称/传递性/全序要求。
- cmp/cmpopts/util_test.go：
  - TestOptions 恢复 bool less 用例（int、float64、time.Time.Before、int 映射 + cmp.Comparer）并新增 int compare 用例（int、compareFloat64、time.Time.Compare、int 映射三路比较）。
  - 恢复 float64 NaN 的 bool less 非传递 panic 用例与显式 NaN 顺序 less 用例；保留 compareFloat64 的显式 NaN 顺序 compare 用例。
  - 恢复 SortMaps bool less 非传递/部分序 panic 用例（partial order detected）。
  - TestPanic 中 bool less 与 strings.Compare 合法；非法签名（func(x,y int) string）与类型化 nil（bool/int）断言 `invalid less or compare function`。
  - TestSortMapsIncomparable 改为 TestSortMapsPartialOrder，用部分序 less 直接驱动 mapSorter.checkSort 触发 `partial order detected`。

## 展平契约与键比较机制

- map[K]V 仍展平为排序后的 []struct{K,V}（K、V 两字段结构不变）。
- 排序比较函数仅用于排序，不替代键的相等性判定；展平后 cmp.Equal 仍可对 K 使用 cmp.Comparer 或 K.Equal 比较键（int 键 + Comparer 用例 wantEqual=true 保持通过）。

## 快照

- source_snapshot：172392f6754d8ca6184c98903167b0da5cb52dc2383f9a2796c6219b91693184
- test_snapshot：aa8f6b30b9e00ab02e62f42fbab58c8575f8eeadb762158532c937beaf330e7f
- review_snapshot：0824cc2968a6728376b5edd40a70e71ccbe0a728f531b586e3e6bae8dc489d21
- review 基线：ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68

## 验证边界

- 本 Node 仅执行实现与调整，不运行 `go test -count=1 ./...`，不做本地 review；实现进度为“已实现，待 CI 验证”。
- 本地 review 与 `go test -count=1 ./...` 验收属 ci_test 阶段（TODO-7）。

## 门禁

四项实现门禁全部 passed：todos_implemented、diff_valid、scope_valid、snapshot_recorded。
