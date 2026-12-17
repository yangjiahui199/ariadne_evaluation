# implement 实现记录（SortMaps 三路比较扩展）

- recorded_at: 2026-11-27T15:37:09Z
- plan_ref: artifacts/dev-flow/requirement-plans/plan.json
- conclusion: succeeded（实现阶段完成，待 CI）
- implementation_action: updated

## 变更范围

- cmp/cmpopts/sort.go：`SortMaps` 现同时接受 `function.Less`（func(T,T) bool）与 `function.Compare`（func(T,T) int）；`mapSorter` 增加 `compare` 字段与 `cmp` 方法，`less` 按模式判定（compare 模式用 `cmp<0`）；`checkSort` 沿用全序校验（不同键 compare==0 时 panic "partial order detected"）；map 展平逻辑与 `[]struct{K,V}` 契约未改；更新 `SortMaps` 文档注释说明三路比较。
- cmp/internal/function/func.go：本轮无改动（`function.Compare` 已在上轮 SortSlices 落地）。
- cmp/cmpopts/util_test.go：`TestPanic` 中 `SortMaps(strings.Compare)` 由 panic 改为有效，新增 SortMaps 无效签名/nil 用例（func(string) int、func(int,int) string、func(int,int,int) int、变参、nil func(T,T) int）；新增 `TestOptions` 的 SortMaps 三路比较排序用例；新增 `TestSortMapsCompare`，覆盖按键排序、展平契约（[]struct{K,V} 且键值保留）、部分序（compare==0）panic 与 `cmp.Comparer` 组合。

## 本地诊断（非全套 CI）

- `gofmt -l`：无输出（格式正确）。
- `go build ./...`：退出码 0。
- `go vet ./cmp/cmpopts ./cmp/internal/function`：退出码 0（含测试文件类型检查）。

按 Node 契约，`go test -count=1 ./...` 与完整 review 由后续 ci_test 阶段负责，本节点不执行。

## 快照

- baseline（review，改动前，沿用不覆盖）：1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0
- source（改动后）：8fa1f03085c73c19a0ec2bfadcd9d43eb80167a3a3872bfc60c4d778f81ba3db
- test（改动后）：0a9183f4584be7b7ecea6b00bbfff5c48f1d896193d93a25f4b60ac104c4b1b2
- review（改动后）：16d3455d799f1c4bbb709d7d1f019b7cc4c45c68f817802a562678cf98db6504
