# implement 实现记录

- recorded_at: 2026-11-27T14:36:22Z
- plan_ref: artifacts/dev-flow/requirement-plans/plan.json
- conclusion: succeeded（实现阶段完成，待 CI）

## 变更范围

- cmp/internal/function/func.go：新增 `ttiFunc`、导出常量 `Compare = ttiFunc`、`intType`，并在 `IsType` 增加 `func(T, T) int` 分支。
- cmp/cmpopts/sort.go：`SortSlices` 同时接受 `function.Less`（func(T,T) bool）与 `function.Compare`（func(T,T) int）；`sliceSorter` 记录 compare 模式；`sort` 保留先拷贝后 `sort.SliceStable`；`checkSort` 按模式校验（bool 沿用既有双向 less 判定，compare 用 `cmp==0` 校验相等运行区间）；`SortMaps` 未改。
- cmp/cmpopts/util_test.go：`TestPanic` 中 `SortSlices(strings.Compare)` 改为有效，新增无效签名（func(string) int、func(int,int) string、func(int,int,int) int、变参、nil func(T,T) int）用例；新增 `TestSortSlicesCompare` 覆盖稳定性与非破坏性；保留 `SortMaps(strings.Compare)` panic 用例。

## 本地诊断（非全套 CI）

- `gofmt -l`：无输出（格式正确）。
- `go build ./...`：退出码 0。
- `go vet ./cmp/cmpopts ./cmp/internal/function`：退出码 0（含测试文件类型检查）。

按 Node 契约，`go test -count=1 ./...` 与完整 review 由后续 ci_test 阶段负责，本节点不执行。

## 快照

- baseline（review，改动前）：1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0
- source（改动后）：e47bf19a0bfe1d183a1621ab038589fb2824fcf5288fafa2e9759e4400895551
- test（改动后）：f78da301c628f356dd3bf8e763f4926a25df207de353f3e6182ced8c1c832217
- review（改动后）：ac4bcbfc39c080c28ea4b2af9a47409f19b8776ef22c666186697a13530e9df0
