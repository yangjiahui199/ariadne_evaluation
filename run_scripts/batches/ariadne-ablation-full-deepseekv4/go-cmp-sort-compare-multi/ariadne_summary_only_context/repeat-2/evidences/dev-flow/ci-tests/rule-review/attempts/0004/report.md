# Rule Review — attempt 0004（REQ-1~REQ-6 三路比较规则核对）

## 结论：passed

本次为本地规则核对，范围限定为有效需求 req-1~req-6（`SortSlices` 三路比较 + `cmp/internal/function/func.go` 的 `func(T,T) int` 识别），对应任务给出的五个核对点。SortMaps 的 req-8~req-12 由 attempt 0003 覆盖，本轮不重复展开。

- 基线快照：`bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`（artifacts/dev-flow/worktree/baseline.json，对应原始基线）
- 当前 source 快照（scope.json `source`：`cmp`+`go.mod` 排除测试）：`552f4988f8713d5e3a5e6e7aeec0154e637994ffbfdc5297f19f187b31be0c05`
- 当前 test 快照（scope.json `test`：各 `*_test.go`/`example_test.go`）：`d414dcca036143502df4ed3cfdafa9d6f12e2e97c6434a2098a06b2a1cfb3c9f`
- 当前 review 快照（scope.json `review`：`.` 排除 `artifacts`/`.dev_sim_data`）：`f164aff684131803a89d601b155c451427205e394912027347496980b15d86d9`

三组快照与 attempt 0003 完全一致，确认当前工作区内容与上次已通过 CI 的代码逐字节相同（本次为对同一代码的本地复验，命令为 `go test ./cmp/cmpopts/...`）。

## 范围核验

| 检查项 | 结果 |
| --- | --- |
| 变更文件 | `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go` |
| 允许文件（allowed_files） | 同上，无越界 |
| 受保护文件改动 | 无 |
| go.mod 改动 | 无 |
| 新增依赖 | 无 |

`git status` 仅上述三个文件为 M；`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工具/产物目录。变更范围符合计划 constraints.allowed_files。

## REQ 规则核对

### REQ-1：`SortSlices` 额外接受 `func(T,T) int` 三路比较（负/零/正）— 符合

- `cmp/cmpopts/sort.go:40`：`if !function.IsType(vf.Type(), function.Less) && !function.IsType(vf.Type(), function.Compare) || vf.IsNil()`。`&&` 先于 `||` 结合，语义为「既非 Less 又非 Compare，或 nil」时 panic，因此 `func(T,T) int`（Compare）被接受。
- `cmp/cmpopts/sort.go:43`：`ss := sliceSorter{vf.Type().In(0), vf, function.IsType(vf.Type(), function.Compare)}` 记录 `isCompare` 标记。
- `cmp/cmpopts/sort.go:90-97` `sliceSorter.less`：`if ss.isCompare { return out.Int() < 0 }`，即负值=前者在前、零/正=不在前，符合三路比较「负/零/正」约定。

### REQ-2：`SortSlices` 既有 `func(T,T) bool` 行为向后兼容 — 符合

- `cmp/cmpopts/sort.go:96`：bool 分支仍 `return out.Bool()`，与原实现一致。
- `cmp/cmpopts/sort.go:76-89` `sliceSorter.checkSort` 逻辑未改，继续复用 `less`，对不一致/不可比较比较器（如 NaN 部分序）仍 panic `"incomparable values detected: want equal elements: %v"`。
- bool 路径排序仍用 `sort.SliceStable`（`sort.go:72`）；bool less 契约要求 total（`if x != y, either less(x,y) or less(y,x)`），total 序下稳定/不稳定排序结果一致，无行为回退。

### REQ-3：三路比较零值时保持稳定顺序 — 符合

- `cmp/cmpopts/sort.go:72`：`sort.SliceStable(dst.Interface(), func(i, j int) bool { return ss.less(dst, i, j) })`。int 形式零值经 `less` 判为「不在前」，稳定排序保留原相对顺序。

### REQ-4：不得就地修改原始输入切片 — 符合

- `cmp/cmpopts/sort.go:66-74` `sliceSorter.sort`：先 `reflect.MakeSlice` 建副本、逐元素 `dst.Index(i).Set(src.Index(i))` 拷贝，再对副本排序并返回副本，原始切片不被修改（bool 与 int 两种形式共用同一实现）。

### REQ-5：`func.go` 新增 `func(T,T) int` 识别（导出 `Compare`）— 符合

- `cmp/internal/function/func.go:25`：新增内部常量 `ttiFunc // func(T, T) int`。
- `cmp/internal/function/func.go:32`：新增导出常量 `Compare = ttiFunc`。
- `cmp/internal/function/func.go:38`：新增 `intType = reflect.TypeOf(int(0))`（精确为内建 `int`）。
- `cmp/internal/function/func.go:67-70` `IsType` 的 `ttiFunc` 分支：`ni == 2 && no == 1 && t.In(0) == t.In(1) && t.Out(0) == intType` 返回 true；不误识别 `func(T,T) float64`、`func(T) int` 等签名。

### REQ-6：非法函数输入仍 panic `"invalid less function"` — 符合

- panic 由 `SortSlices`（`cmp/cmpopts/sort.go:41`）发出：`panic(fmt.Sprintf("invalid less function: %T", lessFunc))`。`func.go` 的 `IsType` 对非法签名返回 false，落入该 panic 分支。
- 覆盖的非法规格：非函数、`func(T,T) float64`、`func(T) int` 等非 `Less`/`Compare` 签名、变参函数（`IsType` 内 `t.IsVariadic()` 返回 false）、以及类型化 nil（`vf.IsNil()` 在 `||` 右支捕获）。

## 结论

REQ-1~REQ-6 五个核对点全部符合三路比较约定：`less` 以 `out.Int()<0` 判定小于、`sort.SliceStable` 稳定排序、`checkSort` 对偏序/不一致比较器 panic、`func.go` 新增 `Compare` 识别 `func(T,T) int`、非法签名 panic `"invalid less function"`。无越界改动，无 go.mod/依赖变更。rule_review 通过。
