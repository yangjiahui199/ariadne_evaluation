# implement 实现记录（累计交付逐项复核：SortSlices/SortMaps 纯 review）

- recorded_at: 2026-11-27T18:54:24Z
- plan_ref: artifacts/dev-flow/requirement-plans/plan.json
- conclusion: succeeded（复用已满足需求的代码，实现阶段完成，待 CI）
- implementation_action: reused（纯 review 未发现缺陷，零代码改动）

## 范围与性质

本轮为 REQ-16 / TODO-15 的纯 review：核对 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 与 `cmp/cmpopts/util_test.go` 中实现、边界、回归测试与公开 GoDoc 是否一致。本地 rule review 与 `go test -count=1 ./...`（含命令/退出码/结果保存）由后续 ci_test 阶段（TODO-16）完成，不属于本节点范围。未发现缺陷，零代码改动。

## 逐项复核结论（六条历史固化行为要点）

### (1) 两种允许签名 `func(T,T) bool` 与 `func(T,T) int`
- `cmp/internal/function/func.go`：新增 `ttiFunc`/`Compare` 常量与 `intType`，`IsType` 的 `ttiFunc` 分支要求「两入参同类型 + 单出参为 int、非变参」；既有 `Less`（`ttbFunc`，两入参同类型 + 返回 bool）语义未变。
- `cmp/cmpopts/sort.go`：`SortSlices` 与 `SortMaps` 均以 `compare := function.IsType(vt, function.Compare)` 后接 `(!compare && !function.IsType(vt, function.Less))` 判定，两种签名均被接受。
- 结论：一致。✅

### (2) 三路比较方向：负=小于、零=相等、正=大于；「小于」任意负值即可
- `sliceSorter.less` / `mapSorter.less` 在 compare 模式用 `ss.cmp(v, i, j) < 0` 判 less；`cmp` 读取返回值 `.Int()`。任何负值均判小于，不要求恰好 -1。
- GoDoc 明确写出「negative if x < y, zero if x == y, positive if x > y」「need only be some negative value; not required to be exactly -1」。
- 回归 `SortSlices(func(x,y int) int { return x - y })` 与 `SortMaps(func(x,y int) int { return x - y })` 实际返回非 ±1 的任意差值，覆盖任意负值/正值方向。
- 结论：一致。✅

### (3) 切片比较为零保持相等元素相对顺序（稳定排序）
- `sliceSorter.sort` 仍先拷贝 `dst` 再 `sort.SliceStable`，稳定排序；`equal` 在 compare 模式以 `cmp==0` 判相等。
- 回归 `TestSortSlicesCompare/stable` 使用仅按 Key 比较的 less（同 Key 元素 compare==0），断言相等元素相对顺序与输入一致。
- 结论：一致。✅

### (4) map 键比较须形成全序（两个不同键不得比较为零）
- `mapSorter.checkSort` 沿用既有全序校验：任一相邻键 `!less` 即 `panic("partial order detected: ...")`；compare 模式下 `less = cmp < 0`，故两个不同键 `cmp==0` 必然触发 panic。
- GoDoc 明确写出「must form a total order over the keys: if x != y, then the comparison must not be zero」。
- 回归 `TestSortMapsCompare/partial order` 用恒返 0 的三路比较断言 panic 且消息含 `partial order detected`。
- 结论：一致。✅

### (5) 既有 `func(T,T) bool` 调用方语义不变
- `sliceSorter.less` / `mapSorter.less` 在 `compare=false` 时仍读 `.Bool()`；`sliceSorter.equal` 在 bool 模式为 `!less(a,b) && !less(b,a)`，其否定 `less(a,b) || less(b,a)` 与改动前 `checkSort` 的 `(ss.less(v, start, i-1) || ss.less(v, i-1, start))` 逻辑等价。
- `sort` 仍用 SliceStable、先拷贝；map 展平 `[]struct{K,V}` 与 `cmp.Comparer` 机制未改。
- 既有 bool less 用例（TestOptions 中 SortSlices/SortMaps bool less 项）全部保留、断言未放宽、结果不变。
- 结论：一致。✅

### (6) 错误签名与类型化 nil 仍按原接口规则拒绝
- `func.go` 的 `IsType` 拒绝参数个数错误、返回非 bool/int、变参、两参数类型不一致（T≠U）。
- `sort.go` 的 `(!compare && !function.IsType(vt, function.Less)) || vf.IsNil()` 保证错误签名与类型化 nil 均 panic `invalid less function`。
- TestPanic 覆盖：`func(string) int`、`func(int,int) string`、`func(int,int,int) int`、变参、`func(int,int) int64`、`func(int,string) bool`、`func(int,int64) int`、`(func(_,_ int) bool)(nil)`、`(func(_,_ int) int)(nil)`、`(func(int) int)(nil)`；并确认 `SortSlices/SortMaps(strings.Compare)` 现为有效（不再 panic）。
- 结论：一致。✅

## 结论

六条要点全部一致，未发现缺陷；按 REQ-15/AC-18 零代码改动。`go.mod` 未变（`go 1.13`）、无新增依赖。仅记录 review 结论与产物，未执行本地 rule review / `go test`（由后续 ci_test 节点承担 TODO-16）。

## 状态

实现阶段 TODO-15 完成；CI 阶段 TODO-13/TODO-14/TODO-16 由 ci_test 节点负责，不在本节点标记完成。本轮无代码变更，不使任何下游证据失效（invalidated_nodes=[]）。
