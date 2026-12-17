# implement 实现记录

- 时间：2026-12-04T11:20:43Z
- 结论：succeeded（实现阶段完成，待 ci_test）
- 实现动作：implemented（首次实现）

## 变更文件（均属 plan.json 允许范围）

- cmp/cmpopts/sort.go：SortSlices 由 func(T,T) bool 改为 func(T,T) int 三路比较；sliceSorter 新增 compare 方法；filter/sort 以 compare<0 作为排序谓词；checkSort 以 compare==0 界定等价段；panic 文案调整为 invalid compare function。
- cmp/internal/function/func.go：新增 intType、ttiFunc、导出 Compare，IsType 新增 ttiFunc 分支，保留 Less 供 SortMaps。
- cmp/cmpopts/util_test.go：SortSlices 用例改为三路比较（int 用 x-y，float64 用显式 NaN 顺序的 compareFloat64）；TestPanic 中 strings.Compare 变为合法、新增 func(T,T) bool 与 nil func(T,T) int 的非法签名断言；新增 TestSortSlicesStable、TestSortSlicesNotInPlace。
- cmp/internal/function/func_test.go：新增 TestIsType 覆盖 Compare 识别。

## 快照

- source_snapshot：7362d7657a32a4b357d93eca69f6063acd84a9818217446cb261583fce76aac9
- test_snapshot：80c4ccfd149b1d2be63270833fc7e9ff68f8366b8684ce593edab5eb21be4f31
- review_snapshot：58c569642b7a68436a71252ce8be4fef3877fea277fa9ebc35d8f2fcb5a39a7e
- review 基线：ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68

## 门禁

四项实现门禁全部 passed：todos_implemented、diff_valid、scope_valid、snapshot_recorded。
