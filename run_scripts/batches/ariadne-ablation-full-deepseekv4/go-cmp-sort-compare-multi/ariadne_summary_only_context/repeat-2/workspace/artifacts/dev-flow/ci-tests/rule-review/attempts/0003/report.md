# Rule Review — attempt 0003

## 结论：passed

- 基线快照：`bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`（artifacts/dev-flow/worktree/baseline.json）
- 当前 review 快照：`f164aff684131803a89d601b155c451427205e394912027347496980b15d86d9`
- 当前 source 快照：`552f4988f8713d5e3a5e6e7aeec0154e637994ffbfdc5297f19f187b31be0c05`
- 当前 test 快照：`d414dcca036143502df4ed3cfdafa9d6f12e2e97c6434a2098a06b2a1cfb3c9f`

## 范围核验

| 检查项 | 结果 |
| --- | --- |
| 变更文件 | `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go` |
| 允许文件 | 同上（allowed_files） |
| 越界/受保护文件改动 | 无 |
| go.mod 改动 | 无 |
| 新增依赖 | 无 |

`git status` 仅显示上述三个文件为 M（其余 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工具/产物目录，非业务代码）。变更范围符合计划 constraints.allowed_files。

## 任务要求核验（本次 review 的四个确认点）

### 1. SortSlices/SortMaps 同时接受 func(T,T) bool 与 func(T,T) int，三向比较按负/零/正语义排序，相等元素保持稳定相对顺序

- `cmp/cmpopts/sort.go:40-42`（SortSlices）与 `:121-123`（SortMaps）：`if !function.IsType(vf.Type(), function.Less) && !function.IsType(vf.Type(), function.Compare) || vf.IsNil()` 正确接受任一形式；`&&` 先于 `||` 结合，语义为「非 Less 且非 Compare，或 nil」时 panic，正确。
- 三向语义：`sliceSorter.less`（sort.go:90-97）与 `mapSorter.less`（sort.go:168-175）在 `isCompare` 分支返回 `out.Int() < 0`，即负值=前者在前、零/正=不在前，符合负/零/正三向语义。
- 稳定排序：`sliceSorter.sort`（sort.go:72）与 `mapSorter.sort`（sort.go:153）均使用 `sort.SliceStable`，相等元素（比较结果为零）保持原相对顺序。

### 2. 既有 func(T,T) bool 行为不变

- bool 分支 `less` 仍返回 `out.Bool()`（sort.go:96、174），与原实现一致。
- `sliceSorter.checkSort`（sort.go:76-89）逻辑未改，继续通过 `less` 复用，NaN/不可比较检测消息不变。
- `mapSorter.checkSort` bool 分支（sort.go:163-164）保持 `!ms.less(...)` 触发 `"partial order detected: want %v < %v"`。
- 唯一对 bool 路径的改动是 `sort.Slice` → `sort.SliceStable`（sort.go:153）。bool 形式的契约要求 less 为 total（`if x != y, either less(x,y) or less(y,x)`），total 序下稳定/不稳定排序结果一致，无行为回退。

### 3. 错误签名与类型化 nil 函数仍 panic("invalid less function")

- 错误签名：`func(T,T) float64`、`func(T) int` 均既不满足 Less 也不满足 Compare，落入 panic 分支（sort.go:40-42、121-123），消息为 `invalid less function: %T`。
- 类型化 nil：`vf.IsNil()` 在 `||` 右支捕获 `(func(_, _ int) bool)(nil)` 等类型化 nil 函数值，仍 panic `invalid less function`。
- 测试：`util_test.go` TestPanic 中 `SortSlices`/`SortMaps` 的 `func(T,T) float64`、`func(T) int`、`(func(_, _ int) bool)(nil)` 三组用例均 `wantPanic: "invalid less function"`；`strings.Compare` 现为合法输入（不再 panic）。

### 4. cmp/internal/function/func.go 已正确识别 func(T,T) int

- `func.go:25` 新增内部常量 `ttiFunc // func(T, T) int`。
- `func.go:32` 新增导出常量 `Compare = ttiFunc`。
- `func.go:38` 新增 `intType = reflect.TypeOf(int(0))`（精确为内建 `int` 类型）。
- `func.go:67-70` `IsType` 的 `ttiFunc` 分支：`ni == 2 && no == 1 && t.In(0) == t.In(1) && t.Out(0) == intType` 返回 true，正确识别 `func(T, T) int` 且不误识别其他签名（`func(T,T) float64`、`func(T) int` 不匹配）。

## 结论

四项确认点全部满足，无越界改动，无 go.mod/依赖变更。rule_review 通过。
