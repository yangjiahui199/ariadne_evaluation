# Rule review：SortSlices/SortMaps 三路比较接口本地 review（ci_test）

- 阶段：`rule_review`
- 结论：`passed`（无规则违规，回归覆盖点全部核验满足）
- 记录时间：2026-11-27T17:16:37Z（本轮按当前工作区重新计算快照并核验）

## 0. 快照与基线

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0` |
| source_snapshot（当前） | `8fa1f03085c73c19a0ec2bfadcd9d43eb80167a3a3872bfc60c4d778f81ba3db` |
| test_snapshot（当前） | `f45aabf68d041e08a56716f56f1f4cbd0c8acef476c6c0b7778a0992718ad114` |
| review_snapshot（当前） | `826f5a198275d2cc6b59aa3b0f93893d25aacaeb50ac98ac3fb14f59cfd70ca6` |

本轮用 `dev_sim snapshot`（0.2.9）按 `artifacts/dev-flow/worktree/scope.json` 范围重算：
- source（`cmp/cmpopts/sort.go` + `cmp/internal/function/func.go`，entry_count=2）→ `8fa1f030…`
- test（`cmp/cmpopts/util_test.go`，entry_count=1）→ `f45aabf6…`
- review（`cmp/`，排除 artifacts，entry_count=43）→ `826f5a19…`

当前三个快照与上一轮（attempts/0003）完全一致，说明工作区源码与测试自上一轮记录后未再变更；本轮 review 对照 `git show HEAD:` 原始基线逐文件核验。

单文件 sha256（当前 vs 基线 `git show HEAD:`）：

| 文件 | 当前 | 基线 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | `a32026b3…` | `79ede0be…` |
| cmp/cmpopts/util_test.go | `4f8bb8a2…` | `e356192a…` |
| cmp/internal/function/func.go | `fd91848b…` | `a44f726c…` |

## 1. 变更范围核验（REQ-5 / AC-7）

`git status` / `git diff HEAD --name-only` 显示实际业务变更仅限三个文件：

- `cmp/cmpopts/sort.go`（允许）
- `cmp/internal/function/func.go`（允许）
- `cmp/cmpopts/util_test.go`（`cmp/cmpopts/*_test.go`，允许）

未出现范围外业务文件变更。`go.mod` / `go.sum` 未出现在 `git status --short` 中，即未变更、无新增 `require`/依赖（保持 `go 1.13`）。`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为未跟踪框架产物，不属业务代码变更。

## 2. 两种选项接受 `func(T,T) int`（REQ-1 / REQ-7 / AC-1 / AC-5 / AC-8）

- `cmp/internal/function/func.go`：新增 `ttiFunc`（`func(T,T) int`）与导出常量 `Compare = ttiFunc`；`IsType` 新增分支 `ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`（`intType = reflect.TypeOf(0)`，精确 `int`，非 `int8/16/32/64`）。既有 `Less = ttbFunc` 等常量与分支未变，纯增量。
- `cmp/cmpopts/sort.go`：`SortSlices` 与 `SortMaps` 均先计算 `compare := function.IsType(vt, function.Compare)`；`sliceSorter`/`mapSorter` 增加 `compare bool` 字段。compare 模式 `less()` 用 `cmp(v,i,j) < 0` 判小于，`cmp()` 用 `[0].Int()` 取值。`SortMaps` 的 `less`/`cmp` 读 `v.Index(i).Field(0)`（键 K）比较，即按键排序。
- 测试：`TestOptions` 新增 `SortSlices(func(x,y int) int { return x-y })`、`SortMaps(func(x,y int) int { return x-y })` 均 `wantEqual: true`；`TestSortSlicesCompare` / `TestSortMapsCompare` 分别固化三路比较的排序/稳定性/非破坏/展平契约/键比较/部分序 panic。

## 3. 既有 `func(T,T) bool` 布尔 less 仍可用且语义不变（REQ-4 / REQ-10 / AC-12）

- `sliceSorter.less`：`compare == false` 时仍为 `ss.fnc.Call(...)[0].Bool()`，与原始实现逐字一致。
- `sliceSorter.equal`：bool 模式 `!ss.less(v,i,j) && !ss.less(v,j,i)`；`checkSort` 中 `!ss.equal(v, start, i-1)` 对 bool 模式展开为 `ss.less(start,i-1) || ss.less(i-1,start)`，与原 `checkSort` 条件严格等价，panic 行为（`incomparable values detected`）不变。
- `sliceSorter.sort`：仍先 `MakeSlice` 拷贝到 `dst` 再 `sort.SliceStable`，不就地改原输入；bool 模式排序与稳定性语义不变。
- `mapSorter.less`：bool 模式仍读 `v.Index(i).Field(0)/Field(1)` 调 `[0].Bool()`；`checkSort`（`partial order detected`）与 `sort`（展平 `[]struct{K,V}`）未改。
- `TestOptions` 既有 bool less 用例（含 float 重复元素、NaN 非全序 panic 等）全部保留、未删改、断言未放宽。

## 4. 非法签名与类型化 nil 仍被拒绝（REQ-11 / REQ-12 / AC-13 / AC-14）

入口校验：

```go
vt := vf.Type()
compare := function.IsType(vt, function.Compare)
if (!compare && !function.IsType(vt, function.Less)) || vf.IsNil() {
    panic(fmt.Sprintf("invalid less function: %T", lessFunc))
}
```

| 输入 | 结果 |
| --- | --- |
| `func(T,T) bool`（合法） | 接受 |
| `func(T,T) int`（合法三路） | 接受 |
| 参数个数错误（`func(string) int`、`func(int,int,int) int`） | panic `invalid less function` |
| 返回类型非 bool/int（`func(int,int) string`、`func(int,int) int64`） | panic `invalid less function` |
| 变参（`func(xs ...int) int`） | panic（`IsType` 顶部 `IsVariadic()` 拒绝） |
| 两参数类型不一致 T≠U（`func(int,string) bool`、`func(int,int64) int`） | panic（`In(0)==In(1)` 不满足） |
| 类型化 nil `(func(T,T) bool)(nil)` / `(func(T,T) int)(nil)` | `vf.IsNil()` → panic |
| 错误签名类型化 nil `(func(int) int)(nil)` | panic（签名先判 false） |

`vf.IsNil()` 仍在同一 `if` 中兜底，未因新增三路分支而丢失。未类型化裸 `nil` 不在既有用例覆盖内，且原实现行为相同，不构成回归。

## 5. 回归覆盖完整性（REQ-6 / AC-15）

- 不跳过旧用例：`cmp/cmpopts/util_test.go` 中无 `t.Skip` / `t.SkipNow` / `t.Skipf`。
- 不放宽断言：既有 bool less/错误签名/类型化 nil 断言全部保留；唯一变更点是 `SortSlices(strings.Compare)` / `SortMaps(strings.Compare)` 由“期望 panic”改为“期望不 panic”——这是本需求明确的合法语义变更（`func(string,string) int` 现为合法三路比较），属于正确更新而非放宽。
- 不用真实外部服务：新增测试仅使用内存数据（切片/map/`cmp.Comparer`），无网络/HTTP/外部进程调用。
- 新回归用例由 `go test -count=1 ./...` 实际运行：`TestSortSlicesCompare`、`TestSortMapsCompare` 与 `TestPanic` 新增条目均在 `go test` 输出 `ok github.com/google/go-cmp/cmp/cmpopts` 下实际执行。

## 6. 结论

- 变更文件 ⊆ 允许范围；`go.mod`/`go.sum` 未变、无新依赖。
- 两种选项均接受 `func(T,T) int`，且按三路语义（负/零/正）排序。
- 既有 `func(T,T) bool` 布尔 less 语义与原始实现严格一致。
- 非法签名与类型化 nil 仍按原接口规则以 `invalid less function` 拒绝。
- 回归覆盖完整：未跳过旧用例、未放宽断言、未用真实外部服务。
- 未发现需要修复的规则或正确性违规。
