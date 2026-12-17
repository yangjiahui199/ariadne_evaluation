# Rule review：SortSlices/SortMaps 三路比较累计交付复核（纯 review）

- 阶段：`rule_review`
- 结论：`passed`（六条历史固化行为要点与改动、边界、回归测试、公开 GoDoc 全部一致，未发现缺陷，零改动）
- 记录时间：2026-11-27T19:02:09Z（本轮按当前工作区重新计算快照并核验）

## 0. 快照与基线

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0` |
| source_snapshot（当前） | `3eb13dc6a20dd0eb69b78f3bbbdb8c35292b1c78ff367e71efc9d405628cf8d0` |
| test_snapshot（当前） | `f45aabf68d041e08a56716f56f1f4cbd0c8acef476c6c0b7778a0992718ad114` |
| review_snapshot（当前） | `4e60241ec3090bb3cb8607a388b640b17021359fd89655912e1c3151c4e17a77` |

本轮用 `dev_sim snapshot`（0.2.9）按 `artifacts/dev-flow/worktree/scope.json` 范围重算（project_root=`cmp`），结果与 `artifacts/dev-flow/ci-tests/ci.json` 及上一轮（attempts/0005）记录完全一致：

- source（`cmpopts/sort.go` + `internal/function/func.go`，entry_count=2）→ `3eb13dc6…`
- test（`cmpopts/util_test.go`，entry_count=1）→ `f45aabf6…`
- review（`cmp/`，排除 artifacts，entry_count=43）→ `4e60241e…`

单文件 sha256（当前 vs 基线 `git show HEAD:`）：

| 文件 | 当前 | 基线 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | `904c6af7…` | `79ede0be…` |
| cmp/cmpopts/util_test.go | `4f8bb8a2…` | `e356192a…` |
| cmp/internal/function/func.go | `fd91848b…` | `a44f726c…` |

三个单文件哈希与上一轮（attempts/0005）一致，说明工作区源码自上一轮后未再变更。`git status --short` 仅显示 `cmp/cmpopts/sort.go`、`cmp/cmpopts/util_test.go`、`cmp/internal/function/func.go` 三个业务文件修改（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为未跟踪框架产物）。`go.mod` 未改动（保持 `go 1.13`），无新增 require/依赖。

## 1. 变更范围核验（REQ-5 / AC-7）

- 变更文件 ⊆ 允许范围：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`。
- 未触碰 `cmp` 包根目录、`go.mod`、`go.sum` 或任何范围外文件。
- 本轮为纯 review：未新增功能、未做非必要改动，未修改任何代码。

## 2. 六条历史固化行为要点逐项核对（REQ-16 / AC-20）

### 要点 1：两种允许签名 `func(T,T) bool` 与 `func(T,T) int`（REQ-1, REQ-7, REQ-11 / AC-1, AC-2, AC-5）

- `cmp/internal/function/func.go` 新增 `Compare = ttiFunc // func(T, T) int`，`IsType` 增加 `ttiFunc` 分支：`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`。
- `SortSlices`/`SortMaps` 入口：`compare := function.IsType(vt, function.Compare)`，`(!compare && !function.IsType(vt, function.Less)) || vf.IsNil()` 时 panic `invalid less function`，即仅接受两种签名。核验一致。

### 要点 2：三路比较方向，负=小于/零=相等/正=大于，「小于」返回任意负值即可（REQ-1 / AC-16）

- compare 模式 `less()` 用 `ss.cmp(v,i,j) < 0`（sort.go:100、sort.go:194）、`equal()` 用 `ss.cmp(v,i,j) == 0`（sort.go:111），只依赖返回值符号，不要求恰好 `-1`。
- GoDoc（sort.go:31–36、sort.go:130–135）写明「negative if x < y, zero if x == y, and positive if x > y」与「A "less than" result need only be some negative value; it is not required to be exactly -1」。核验一致。

### 要点 3：切片比较为零时稳定排序（REQ-2 / AC-3, AC-17）

- `sliceSorter.sort` 使用 `sort.SliceStable`（sort.go:80）；compare 模式相等（cmp==0）的元素维持原始相对顺序。
- `checkSort` 通过 `equal()`（compare 模式为 `cmp==0`）校验相等运行区间；bool less 模式下 `!equal == (less(i,j) || less(j,i))`，与原始实现逐字等价。
- 回归用例 `TestSortSlicesCompare/stable`（util_test.go:1170）验证稳定性。核验一致。

### 要点 4：map 键须形成全序（REQ-7 / AC-9, AC-17）

- `mapSorter.checkSort`（sort.go:186–192）在相邻键不满足 `less(v,i-1,i)`（compare 模式即 `cmp < 0`）时 panic `partial order detected`，即要求键上严格全序、两个不同键不得比较为零。
- 回归用例 `TestSortMapsCompare/partial order`（util_test.go:1260）验证 compare 返回 0 时 panic。核验一致。

### 要点 5：既有 bool less 调用方语义不变（REQ-4, REQ-10 / AC-5, AC-12）

- 非 compare 模式 `less()` 分支 `return ss.fnc.Call(...)[0].Bool()` 与原始实现一致；`sort.SliceStable`（切片）与 `sort.Slice`（map）调用不变。
- `checkSort` bool less 模式经 `equal()` 改写后与原逻辑（`ss.less(v,start,i-1) || ss.less(v,i-1,start)`）逻辑等价。
- `TestOptions` 既有 bool less 用例（SortSlices/SortMaps、NaN、非传递 panic 等）全部保留、断言未放宽。核验一致。

### 要点 6：非法签名与类型化 nil 按原接口规则拒绝（REQ-11, REQ-12 / AC-13, AC-14）

- `IsType` 对变参（`t.IsVariadic()`）、参数个数错误、返回类型非 bool/int、两参数类型不一致（`t.In(0)==t.In(1)`）均返回 false，入口 panic `invalid less function`。
- `vf.IsNil()` 对类型化 nil（含 `func(T,T) bool`/`func(T,T) int` 的 nil 与错误签名 nil）均 panic `invalid less function`。
- `TestPanic` 覆盖：`SortSlices/SortMaps(strings.Compare)` 改有效、bool/int 类型化 nil、`func(string) int`、`func(int,int) string`、`func(int,int,int) int`、变参、`func(int,int) int64`、`func(int,string) bool`、`func(int,int64) int`、`(func(int) int)(nil)` 等。核验一致。

## 3. 边界与回归测试核验（REQ-6 / AC-15）

- `TestSortSlicesCompare`：stable / non-destructive（验证非破坏式，REQ-3 / AC-4）。
- `TestSortMapsCompare`：sort keys and flatten（验证展平 `[]struct{K,V}` 契约与键值保留，REQ-8/REQ-9 / AC-10/AC-11）、partial order、comparer。
- 新增用例均无需真实外部服务、未跳过旧用例、未放宽既有断言，均由 `go test -count=1 ./...` 实际运行（见 unit-test/attempts/0006）。
- 既有 `strings.Compare` 用例由「wrong signature panic」正确改为「valid」（符合 REQ-1/AC-2、REQ-7/AC-5 的既定行为变更，非断言放宽）。

## 4. 公开 GoDoc 说明核验（REQ-13, REQ-14 / AC-16, AC-17）

- 两种允许签名（sort.go:17–20、sort.go:120–122）、三路方向与「任意负值」、切片稳定（sort.go:35–36）、map 键全序（sort.go:134–135）均准确；既有 bool less 语义说明（Deterministic/Irreflexive/Transitive，SortMaps 另有 Total）与 map 展平契约说明保留；兼容示例已补充。核验一致。

## 5. 结论

- 六条行为要点与改动、边界、回归测试、公开 GoDoc 全部一致。
- 未发现任何缺陷，本轮为纯 review，零改动。
- `go test -count=1 ./...` 退出码 0，全包通过（见 unit-test/attempts/0006）。
