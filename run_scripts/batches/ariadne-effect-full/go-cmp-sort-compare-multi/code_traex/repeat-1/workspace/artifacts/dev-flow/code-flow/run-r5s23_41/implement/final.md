完成。

实现阶段已完成并核验通过，固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。

本轮实际工作：

- **`cmp/internal/function/func.go`**：新增 `ttiFunc`（`func(T,T) int`）常量、导出 `Compare`、`intType`，并在 `IsType` 增加三路比较类型识别分支。
- **`cmp/cmpopts/sort.go`**：`SortSlices` 同时接受 `func(T,T) bool` 与 `func(T,T) int`；`sliceSorter` 增加 `compare` 标志，`less` 对三路比较按 `out.Int() < 0` 判定小于；排序继续在副本上使用 `sort.SliceStable`，零相等保持稳定顺序、不就地修改原输入，`SortMaps` 不变。
- **测试**：`util_test.go` 增加 `strings.Compare` 三路排序与降序 int 用例、调整 `TestPanic`（`SortSlices(strings.Compare)` 现合法、新增 nil compare panic）；新增 `cmp/cmpopts/sort_test.go` 覆盖零相等稳定顺序与不就地修改原输入；现有 bool 调用方用例保留。

核验结果：
- `go test -count=1 ./...` 退出码 **0**，全部包 ok。
- `gofmt -l`、`go vet` 均通过。
- 变更严格落在允许范围内，`go.mod` 未改动、未新增依赖。

业务产物已保存：`implementation.json`（action=updated，invalidated_nodes=["ci_test"]）、`changes.diff`、`source.json`（新 source/test/review 快照）、`gate.json`（四项门禁全部 passed）、`changes.jsonl`、`logs/review.log`、`logs/ut.log`；`scope.json` 因新增测试文件更新了 test 范围与 source 排除。