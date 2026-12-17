完成。

本轮按 `dev_flow/ci_test` 执行了「复核累计交付」：在当前候选上逐项 review 了已完成的 `cmpopts.SortSlices / SortMaps` 三路比较改动、边界、回归测试与公开 GoDoc，并执行了 `go test -count=1 ./...`，仅做 review 和 UT，未执行编译/部署/功能/AB/CD。

**Review 结论（no_defects，无新改动）**
- 变更范围：仅 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`、新增 `cmp/cmpopts/sort_test.go`，`go.mod` 未改动（sha256 与 baseline 一致），全部落在允许范围内。
- 实现一致性：`function.Compare`（func(T,T) int）类型识别、`sliceSorter/mapSorter` 的 `compare` 分支与 `less` 的 `out.Int()<0` 判定、`sort.SliceStable` 稳定排序不改原输入、`mapSorter.checkSort` 拒绝部分序、展平契约与 `cmp.Comparer` 机制、输入校验（错误签名与类型化 nil 均 `panic("invalid less function")`）以及公开 GoDoc（两种签名+兼容、负值方向、切片稳定性、map 全序、兼容示例）均与 req-1..req-10 / acc-1..acc-25 一致。
- 快照无漂移：重算 source=`9edb79ff…`、test=`d835854…`、review=`620c3f13…`，与 implement 记录完全一致。
- gofmt 干净，无 t.Skip/build tag/外部服务，未删除或放松旧用例。

**UT 结果**
- `go test -count=1 ./...` 退出码 0，全部 package 通过（cmp、cmpopts、internal/diff、internal/function、internal/value 为 ok）。
- 针对性 `TestSortSlicesCompare` / `TestSortMapsCompare` 与 `TestPanic/Sort*` 全部 PASS、无 SKIP。
- 覆盖率按原始口径：cmpopts 96.1%、function 48.6% statements（无阈值要求）。

证据已落盘到 `artifacts/dev-flow/ci-tests/`（rule-review/0007、unit-test/0007、ci.json、gate.json、input.json、results.jsonl、logs），并已将固定门禁文件写为 `{"conclusion": "succeeded"}`。