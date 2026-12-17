完成。

本轮 implement 已按要求执行：

**实现变更**（均在允许范围 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、相关 `cmp/cmpopts` 测试内）：
- `cmp/cmpopts/sort.go`：`SortMaps` 复用 `function.Compare`（`func(T,T) int`），与 `SortSlices` 使用同一比较约定 —— 同时接受 `func(T,T) bool` 与 `func(T,T) int`；`mapSorter` 增加 `compare` 标志，三路比较按键 K 以 `out.Int() < 0` 判定小于；`checkSort` 复用严格小于语义，非全序三路比较仍会被检测。展平契约 `map[K]V → []struct{K,V}` 保持不变，`cmp.Comparer` 仍能比较键 K。
- `cmp/cmpopts/util_test.go`：新增 `SortMaps` 三路比较 + `cmp.Comparer` 用例、部分三路比较 panic 用例；`TestPanic` 将 `SortMaps(strings.Compare)` 改为合法并新增 nil compare panic 校验。
- `cmp/cmpopts/sort_test.go`：新增 `TestSortMapsCompare`（按键排序、展平契约 + `cmp.Comparer` 比较键、不就地修改原 map）。
- `func.go` 与 `go.mod` 无需进一步改动（`Compare` 类型识别上一轮已就绪，Go 版本无需提升）。

**review + UT**：
- 本地 review 已落盘 `logs/review.log`。
- `go test -count=1 ./...` 退出码 `0`，全部包通过；输出落盘 `logs/ut.log`。
- `gofmt`、`go vet` 均通过。

**产物**：`implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`input.json` 均已更新，快照重算（source/test/review 三组 ID 已写入）。

固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。