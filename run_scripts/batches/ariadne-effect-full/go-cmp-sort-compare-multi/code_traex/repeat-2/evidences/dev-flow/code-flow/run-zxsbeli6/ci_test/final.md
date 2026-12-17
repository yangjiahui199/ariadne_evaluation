完成。

本轮 ci_test（复核累计交付，TODO-CI-006）已实际执行并核验通过，固定结果文件已写入 `{"conclusion": "succeeded"}`。

核验与执行摘要：

**上游前置**
- requirement-plans `result.json`: succeeded（ab_required=false, cd_required=false）
- implementations `result.json`: succeeded
- ci-tests `result.json`: 由 running 重写为 succeeded

**review（rule-review/attempts/0006）**
- 变更文件仅在允许目录：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`（source），`cmp/cmpopts/util_test.go`、`cmp/cmpopts/sort_test.go`（test）；未改 `func_test.go`、`go.mod`、依赖。
- 快照核验：source `bc681f13…`、test `f0b4cdee…`、review `3d20a231…`（49 项，基线 `ae134cfb…` 48 项，changed=3/added=1/removed=0），与上一轮一致，代码无新改动。
- 逐项核对无缺陷：三路比较（`function.Compare`，`out.Int()<0` 判小于，任意负值视为小于）、`sort.SliceStable` 稳定 + 不就地改输入（`sort()` 先拷贝）、SortMaps 按键排序（`Field(0)`）+ 严格全序（`checkSort` 在 compare>=0 时 panic partial order）、展平 `[]struct{K,V}` 契约、旧 `func(T,T) bool` 兼容（`function.Less`）、错误签名与类型化 nil 拒绝、自动化回归与 GoDoc 四项说明一致。

**UT（unit-test/attempts/0006）**
- `go test -count=1 ./...` 退出码 0（5 个含测试包全部 ok）。
- `TestSortSlicesSortMapsRegression` 17 个子测试全部 PASS（0 FAIL、0 SKIP）；cmpopts 语句覆盖率 95.7%。

未创建任何 dev_sim compile/deploy/test/ab/cd 任务；compile/deploy/functional_test 按任务边界标记 not_run（非 failed）。命令、退出码、覆盖率与回归 verbose 输出已落盘至 attempts/0006，主产物 ci.json、gate.json、input.json、results.jsonl、logs/ci-round-0006.json 均已更新。