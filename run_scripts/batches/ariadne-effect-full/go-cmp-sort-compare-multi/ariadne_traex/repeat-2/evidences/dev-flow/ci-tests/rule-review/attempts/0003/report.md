# Rule review：保护旧 less 与输入校验（ci_test 本地 review）

- 阶段：`rule_review`
- 结论：`passed`（无规则违规，两条保护均已满足）
- 记录时间：2026-11-27T16:23:02Z（快照在本轮重算并核验）

## 1. 快照与基线

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0` |
| review_snapshot（当前） | `826f5a198275d2cc6b59aa3b0f93893d25aacaeb50ac98ac3fb14f59cfd70ca6` |
| source_snapshot（当前） | `8fa1f03085c73c19a0ec2bfadcd9d43eb80167a3a3872bfc60c4d778f81ba3db` |
| test_snapshot（当前） | `f45aabf68d041e08a56716f56f1f4cbd0c8acef476c6c0b7778a0992718ad114` |

- 上述三个当前快照由 `dev_sim snapshot`（version 0.2.9）按 `artifacts/dev-flow/worktree/scope.json` 范围在本轮重新计算：
  - source（`cmpopts/sort.go` + `internal/function/func.go`，entry_count=2）→ `8fa1f030…`
  - test（`cmpopts/util_test.go`，entry_count=1）→ `f45aabf6…`
  - review（`.`，entry_count=43）→ `826f5a19…`
- `source_snapshot` 与上一轮（SortMaps 扩展轮）的 `8fa1f030…` 完全一致，说明本轮 `sort.go` 与 `func.go` 源码未再改动（本轮为“保护/校验”性质，仅新增测试固化边界，符合 TODO-9“func.go 无需改动”）。
- `test_snapshot` 相对上一轮 `0a9183f4…` 发生变化，对应 `util_test.go` 新增的边界保护用例（错误签名、T≠U、非 bool/int 返回、类型化 nil）。
- `baseline_snapshot` 对应的 `artifacts/dev-flow/worktree/baseline.json`（sort.go `79ede0be…`、util_test.go `e356192a…`、func.go `a44f726c…`）与 `git show HEAD:` 原始文件一致，基线真实。

## 2. 变更范围核验（REQ-5 / AC-7）

`git status` 与 `git diff HEAD --name-only` 显示实际业务变更仅限：

- `cmp/cmpopts/sort.go`（允许）
- `cmp/internal/function/func.go`（允许）
- `cmp/cmpopts/util_test.go`（`cmp/cmpopts/*_test.go`，允许）

未出现范围外业务文件变更；`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 均为未跟踪框架产物，不属业务代码变更。

- `go.mod`：未变更，`go 1.13` 保持原样，无新增 `require` / 依赖；`go.sum` 未变更。满足 REQ-5 约束（允许范围：最多升到 1.21 且不加依赖；本次无需变更，也无新增依赖，故按任务说明无需复核工具链版本）。

## 3. 保护一：现有 `func(T,T) bool` 布尔 less 用户语义不变（REQ-10 / AC-12）

与原始基线（`git show HEAD:`）逐行比对，bool less 路径完全等价：

- `sliceSorter.less`：`compare == false` 时仍为 `ss.fnc.Call(...)[0].Bool()`，与原实现逐字一致。
- `sliceSorter.equal`：bool 模式 `!ss.less(v,i,j) && !ss.less(v,j,i)`；`checkSort` 中 `!ss.equal(v, start, i-1)` 对 bool 模式展开为 `ss.less(start,i-1) || ss.less(i-1,start)`，与原 `checkSort` 条件严格等价，panic 行为（`incomparable values detected`）不变。
- `sliceSorter.sort`：仍先 `MakeSlice` 拷贝到 `dst` 再 `sort.SliceStable`，不就地改原输入；bool 模式排序与稳定性语义不变。
- `mapSorter.less`：bool 模式仍读 `v.Index(i).Field(0)/Field(1)` 调 `[0].Bool()`；`checkSort`（`partial order detected`）与 `sort`（展平为 `[]struct{K,V}`）未改动。
- 本轮 `sort.go`/`func.go` 源码快照与上一轮一致（未改动），既有的 bool less 用例（SortSlices/SortMaps、float 重复元素、NaN 非全序 panic、MyTime 非可赋值等）在 `TestOptions` 中全部保留且无删改，回归无风险。

结论：现有 `func(T,T) bool` 布尔 less 用户的排序结果、稳定性、checkSort 校验与 panic 行为与原始实现一致。

## 4. 保护二：错误签名与类型化 nil 仍按原接口规则拒绝（REQ-11 / REQ-12 / AC-13 / AC-14）

### 4.1 `cmp/internal/function/func.go`

- 新增 `ttiFunc` 及导出常量 `Compare = ttiFunc`，语义 `func(T,T) int`；`intType = reflect.TypeOf(0)`（精确 `int`，非 `int8/int16/int32/int64`）。
- `IsType` 新增 `case ttiFunc`：`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`。
- 顶部前置判断 `t == nil || t.Kind() != reflect.Func || t.IsVariadic()` 对所有类型成立（变参直接拒绝）。
- 既有常量 `Less/Equal/Transformer/ValueFilter/ValuePredicate/KeyValuePredicate` 及对应分支未变，`Less = ttbFunc`（`func(T,T) bool`）语义不变，纯增量无回归。

### 4.2 `cmp/cmpopts/sort.go` 输入校验

`SortSlices` / `SortMaps` 的入口校验逻辑为：

```go
vt := vf.Type()
compare := function.IsType(vt, function.Compare)
if (!compare && !function.IsType(vt, function.Less)) || vf.IsNil() {
    panic(fmt.Sprintf("invalid less function: %T", lessFunc))
}
```

按输入逐类核验：

| 输入 | compare | IsType(Less) | 结果 |
| --- | --- | --- | --- |
| `func(T,T) bool`（合法） | false | true | 接受 |
| `func(T,T) int`（合法三路） | true | （短路不评估） | 接受 |
| 参数个数错误（如 `func(string) int`、`func(int,int,int) int`） | false | false | panic |
| 返回类型非 bool/int（如 `func(int,int) string`、`func(int,int) int64`） | false | false | panic |
| 变参（如 `func(xs ...int) int`） | false | false | panic（前置变参判断拒绝） |
| 两参数类型不一致 T≠U（如 `func(int,string) bool`、`func(int,int64) int`） | false | false | panic（`In(0)==In(1)` 不满足） |
| 类型化 nil `(func(T,T) bool)(nil)` | false | true | `vf.IsNil()` 为 true → panic |
| 类型化 nil `(func(T,T) int)(nil)` | true | （短路） | `vf.IsNil()` 为 true → panic |
| 错误签名类型化 nil（如 `(func(int) int)(nil)`） | false | false | panic（签名先判 false，仍 panic） |

- `vf.IsNil()` 仍在同一 `if` 中兜底，未因新增三路分支而丢失；bool 与 int 两种类型化 nil、以及错误签名的类型化 nil 均以 `invalid less function` 拒绝，与原接口规则一致。
- 注：未类型化裸 `nil`（`SortSlices(nil)`）不在本仓库既有用例覆盖内，且原实现对其行为相同（`reflect.ValueOf(nil)` 为零值），不构成回归。

### 4.3 测试固化（`cmp/cmpopts/util_test.go`）

- `TestPanic` 对 `SortSlices` / `SortMaps` 分别新增/保留：
  - 合法：`strings.Compare`（`func(string,string) int`）→ 期望不 panic（`wantPanic` 为空）。
  - 类型化 nil：`(func(_,_ int) bool)(nil)`、`(func(_,_ int) int)(nil)`、`(func(int) int)(nil)` → 期望 `invalid less function`。
  - 错误签名：`func(string) int`、`func(int,int) string`、`func(int,int,int) int`、`func(xs ...int) int`、`func(x,y int) int64`、`func(x int, y string) bool`、`func(x int, y int64) int` → 均期望 `invalid less function`。
- 既有 `SortSlices(strings.Compare)`/`SortMaps(strings.Compare)` 由“panic”改为“有效”，符合 REQ-1/REQ-7；其余既有断言（含 bool less nil 用例）未删改、未放宽。

## 5. 结论

- 变更文件 ⊆ 允许范围；`go.mod`/`go.sum` 未变、无新依赖。
- 保护一（REQ-10/AC-12）：现有 `func(T,T) bool` 布尔 less 用户语义与原始实现严格一致。
- 保护二（REQ-11/REQ-12/AC-13/AC-14）：错误签名与类型化 nil 函数仍按原接口规则以 `invalid less function` 拒绝，测试已固化。
- 未发现需要修复的规则或正确性违规。
