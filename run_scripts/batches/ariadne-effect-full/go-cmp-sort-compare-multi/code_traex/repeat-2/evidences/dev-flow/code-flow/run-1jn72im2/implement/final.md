完成

implement 阶段已执行并核验通过，固定结果文件已写入 `{"conclusion": "succeeded"}`。

本轮落实 TODO-IMP-003（REQ-OLD-011 / REQ-VAL-012 / REQ-SRT-004 / REQ-SMP-008）：

- `cmp/cmpopts/sort.go`：`SortSlices`/`SortMaps` 校验由仅 `function.Compare` 改为同时接受 `function.Less`（`func(T,T) bool`）与 `function.Compare`（`func(T,T) int`），并保留 `vf.IsNil()` 拒绝类型化 nil；`sliceSorter`/`mapSorter` 增加 `cmp3` 分派，`less()` 按形态取 `Int()<0` 或 `Bool()`，`sliceSorter.equal()` 分别按三路双向 `==0` 或 bool 双向 `!less` 判定相等，保持稳定排序、副本排序、按键排序、partial order 检测、展平 `[]struct{K,V}` 与 `cmp.Comparer` 比较键机制；doc 注释同步更新。
- `cmp/cmpopts/util_test.go`：恢复/新增 `SortSlices(func(x,y int) bool)`、`SortMaps(func(x,y time.Time) bool)` 调用方用例；`TestPanic` 修正为 bool/int 均合法、错误签名（`func(T) bool`、`func(T,T) string`）与类型化 nil（`(func(T,T) bool)(nil)`、`(func(T,T) int)(nil)`）仍 panic `invalid less function`。
- `cmp/internal/function/func.go` 本轮未改动（复用已有 `Less`/`Compare` 类型识别）。

验证：`go test -count=1 ./...` 退出码 0（cmp、cmp/cmpopts、cmp/internal/diff、cmp/internal/function、cmp/internal/value 均 ok）。

产物已落盘：`implementation.json`、`source.json`（快照 bed06995…/d0fcc081…/d6a7b932…，时间 2026-11-27T15:38:17Z）、`gate.json`（四项 passed）、`changes.diff`、`changes.jsonl`、`input.json`、`logs/`（含 review 与 UT 证据），最后发布 `result.json` 为 `succeeded`。