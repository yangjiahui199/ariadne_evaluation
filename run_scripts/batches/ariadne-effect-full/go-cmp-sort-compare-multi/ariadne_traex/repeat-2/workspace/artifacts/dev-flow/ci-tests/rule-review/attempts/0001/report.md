# Rule review：SortSlices 三路比较支持（ci_test 本地 review）

- 阶段：`rule_review`
- 结论：`passed`（无规则违规）
- 生成时间：2026-11-27T14:44:48Z（快照重算）/ 2026-11-27T14:48:50Z（报告）

## 1. 快照与基线

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0` |
| review_snapshot（当前） | `ac4bcbfc39c080c28ea4b2af9a47409f19b8776ef22c666186697a13530e9df0` |
| source_snapshot（当前） | `e47bf19a0bfe1d183a1621ab038589fb2824fcf5288fafa2e9759e4400895551` |
| test_snapshot（当前） | `f78da301c628f356dd3bf8e763f4926a25df207de353f3e6182ced8c1c832217` |

- 上述三个当前快照由 `dev_sim snapshot`（version 0.2.9）按 `artifacts/dev-flow/worktree/scope.json` 范围重新计算，与 `implementations/source.json` 记录的 ID 完全一致，说明当前工作区与实现节点产出一致、未被后续改动污染。
- baseline_snapshot 对应的 `artifacts/dev-flow/worktree/baseline.json` 逐文件 sha256 与 `git show HEAD:` 的原始文件 sha256 一致（sort.go `79ede0be…`、util_test.go `e356192a…`、func.go `a44f726c…`），确认基线真实对应原版基线。

## 2. 变更范围核验（REQ-5 / AC-7）

`git status` 与 `git diff` 显示实际变更仅限：

- `cmp/cmpopts/sort.go`（允许）
- `cmp/internal/function/func.go`（允许）
- `cmp/cmpopts/util_test.go`（`cmp/cmpopts/*_test.go`，允许）

未出现范围外业务文件变更；`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 均为未跟踪框架产物，不属业务代码变更。

- `go.mod`：未变更，`go 1.13` 保持原样，无新增 `require` / 依赖。满足 REQ-5 约束（允许范围：最多升到 1.21 且不加依赖；本次无需变更）。
- `SortMaps`：`sort.go` 中 `SortMaps` 函数体与 `mapSorter` 完全未改动，仍仅接受 `function.Less`。测试中 `SortMaps(strings.Compare)` 的 panic 用例保留不变。

## 3. 代码正确性 review

### 3.1 `cmp/internal/function/func.go`

- 新增 `ttiFunc` 及导出常量 `Compare = ttiFunc`，语义 `func(T,T) int`。
- `IsType` 新增分支：`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`，其中 `intType = reflect.TypeOf(0)`（即精确 `int`，与文档 `func(T,T) int` 一致）。
- 既有常量 `Less/Equal/Transformer/ValueFilter/ValuePredicate/KeyValuePredicate` 语义未变；`IsType` 的变参/非函数前置判断不变。
- 结论：纯增量、无回归。

### 3.2 `cmp/cmpopts/sort.go`

- `SortSlices` 先取 `vt := vf.Type()`，用 `function.IsType(vt, function.Compare)` 判定三路模式，否则回退 `function.Less`；`vf.IsNil()` 仍在同一条 `if` 中兜底 panic（`invalid less function`）。nil（bool 与 int 两种）均会被拦截。
- `sliceSorter` 增加 `compare` 标志：
  - `less`：compare 模式用 `ss.cmp(v,i,j) < 0`；bool 模式沿用原 `[0].Bool()`。
  - `equal`：compare 模式 `cmp==0`；bool 模式 `!less(i,j) && !less(j,i)`（与原 `checkSort` 中 `less(a,b) || less(b,a)` 的取反严格等价，bool 模式无行为变化）。
  - `checkSort`：`if start >= 0 && !ss.equal(v, start, i-1)`。对 bool 模式等价于原 `ss.less(start,i-1) || ss.less(i-1,start)`；对 compare 模式等价于“相等运行区间首尾比较不为 0 即 panic”。
- 非破坏（REQ-3）：`sort` 仍先 `MakeSlice` 拷贝到 `dst` 再 `sort.SliceStable(dst.Interface(), …)`，不改 `src`。
- 稳定（REQ-2）：继续使用 `sort.SliceStable`；compare 模式相等元素（cmp==0）保持原相对顺序。
- 兼容（REQ-4）：bool less 路径完全保留；`SortMaps` 未变。
- 结论：实现与 TODO-1/2/3 及 REQ-1/2/3/4 一致，未发现缺陷。

### 3.3 `cmp/cmpopts/util_test.go`

- `TestOptions` 新增三路比较排序用例（`func(x,y int) int { return x - y }`，x/y 为 0..9 排列）→ `wantEqual: true`，覆盖 REQ-1 排序正确性。
- 新增 `TestSortSlicesCompare`：
  - `stable`：按 Key 三路比较、Key 相等的元素校验原相对顺序，覆盖 REQ-2（AC-3）。
  - `non-destructive`：`cmp.Equal(x, []int{1,2,3}, opts...)` 后 `reflect.DeepEqual(x, orig)` 断言原切片未变，覆盖 REQ-3（AC-4）。
- `TestPanic`：
  - `SortSlices(strings.Compare)` 由“panic”改为“有效”（`func(string,string) int` 现被接受），覆盖 REQ-1（AC-2）。
  - 新增 nil 三路比较、`func(string) int`、`func(int,int) string`、`func(int,int,int) int`、变参 `func(xs ...int) int` 等无效签名用例，均期望 `invalid less function`（AC-2）。
  - `SortMaps(strings.Compare)` 的 panic 用例保留，确认 `SortMaps` 不被扩展（AC-5）。
- 既有 bool less 用例（`func(x,y int) bool`、float 重复元素、NaN 非全序 panic 等）保持不变。

## 4. 结论

- 变更文件 ⊆ 允许范围；`go.mod` 未变、无新依赖；`SortMaps` 语义未变。
- 代码与测试实现符合 REQ-1..REQ-5 及 AC-1..AC-5、AC-7。
- 未发现需要修复的规则或正确性违规。
