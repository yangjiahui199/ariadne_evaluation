# Rule Review Report — attempt 0005

- status: passed
- reviewed files: cmp/cmpopts/sort.go, cmp/internal/function/func.go, cmp/cmpopts/util_test.go
- baseline_snapshot: ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68
- review_snapshot: 3cefd0ccd2996b3e4aeda002bee926b31008d62862f2e89d9c595abc7802803f
- review_snapshot_generated_at: 2026-12-05T10:17:20Z

## 1. 改动范围（REQ-6 / ACC-7 / ACC-17）

- `git diff` 命中的已跟踪文件仅 3 个，全部落在 plan.json `allowed_paths`：
  - `cmp/cmpopts/sort.go` ✓（业务实现与公开 GoDoc 更新，确有必要）
  - `cmp/internal/function/func.go` ✓（业务实现，确有必要）
  - `cmp/cmpopts/util_test.go` ✓（回归测试）
- 未触碰 `forbidden_paths`（其他业务源码、其他 internal 源码、go.mod、go.sum）。
- review 范围快照（entry_count=48）与基线快照（entry_count=48）逐文件比对，仅上述 3 个文件 sha256 变化，无新增/删除文件：
  - `cmp/cmpopts/sort.go`: `79ede0be…` → `922ae88e…`
  - `cmp/cmpopts/util_test.go`: `e356192a…` → `c03fbf47…`
  - `cmp/internal/function/func.go`: `a44f726c…` → `879fa31d…`

## 2. go.mod 与依赖（REQ-6 / ACC-7）

- `go.mod` 未修改：基线与当前 review manifest 中 go.mod 的 sha256 均为 `e7c7669d…`；Go 最低版本保持 `go 1.13`（≤ 1.21，无需升版本）。
- 仓库无 `go.sum`，未新增任何依赖（`dependencies.external_added` 为空）。
- 工具链为 `go1.24.4`，可正常处理 `go 1.13` 模块。

## 3. 公开 GoDoc 覆盖核验（REQ-12 / ACC-15 / ACC-16 / ACC-17）

`cmp/cmpopts/sort.go` 中 `SortSlices` 与 `SortMaps` 的公开 GoDoc 已更新且正确覆盖全部要求：

- **两种合法签名**：均声明「func(T, T) bool or func(T, T) int」。
- **int 模式语义**：均声明「any negative value means x < y (it need not be exactly -1)」、正值大于、0 相等——判定以 <0 为准，不保证恰好 -1。
- **0 稳定顺序**：均声明「Elements that compare equal maintain their original relative order」（排序使用 `sort.SliceStable`）。
- **不就地修改输入**：均声明「the input slices/maps are not modified in place; a new sorted/flattened slice is returned」。
- **map 键全序**：`SortMaps` 声明「must define a total order over the keys: distinct keys must compare non-zero, so that the flattened entries are sorted by key in ascending order」。
- **展平契约与 cmp.Comparer/K.Equal 机制**：`SortMaps` 保留原「flattens map[K]V types to be a sorted []struct{K,V}」说明，并保留「[cmp.Equal] is able to use [cmp.Comparer] options on K or the K.Equal method」说明，未改变展平契约。
- **旧 bool 调用方不受影响**：均声明「Existing callers that pass a "func(T, T) bool" less function continue to work unchanged」。
- **错误签名与类型化 nil 拒绝**：均声明「Any other function signature, or a typed nil function of either signature … is rejected with a panic of the form "invalid less function: ..."」。
- **兼容示例**：`SortSlices` 提供 `func(x, y int) bool` 与 `func(x, y int) int { return x - y }` 两个示例；`SortMaps` 提供 `func(x, y string) bool` 与 `func(x, y string) int { return strings.Compare(x, y) }` 两个示例。

结论：仅更新说明与兼容示例，未新增功能、未改动可执行逻辑（`sort.go` 中除注释外仅 `SortSlices`/`SortMaps` 的三路分派与 `less`/`sort`/`checkSort` 三路适配，属 REQ-1/REQ-8/REQ-2/REQ-3/REQ-9 要求的功能实现）。

## 4. 未跳过旧用例 / 未放宽既有断言 / 未使用真实外部服务（REQ-11 / ACC-14）

- **未跳过旧用例**：`cmp/cmpopts/util_test.go` 中无 `t.Skip` / `t.Skipf`，无 `//go:build` / `// +build` build tag 排除；`TestOptions`、`TestPanic` 等既有用例均保留，由 `go test -count=1 ./...` 实际发现并运行（见 unit-test attempt 0005 的 verbose 输出，`TestOptions/SortSlices`、`TestOptions/SortMaps`、`TestPanic/SortSlices`、`TestPanic/SortMaps` 子用例全部 RUN 且 PASS）。
- **未放宽既有断言**：`TestPanic` 中仅 `SortSlices(strings.Compare)` 与 `SortMaps(strings.Compare)` 两个用例由「错误签名 panic」改为「合法三路比较（无 panic）」，这是本需求（REQ-1/REQ-8，`func(T,T) int` 变为合法签名）的必然结果，且 plan.json `ACC-6`/`ACC-13` 明确要求该替换。两处替换同时保留并扩展了负向覆盖：
  - 新增 `func(x int) int`（错误签名）panic 用例；
  - 新增 `func(x,y int) string`（错误签名）panic 用例；
  - 保留 `(func(_,_ int) bool)(nil)` 类型化 nil panic 用例；
  - 新增 `(func(_,_ int) int)(nil)` 类型化 nil panic 用例。
  其余既有 bool 比较器用例与 panic 断言均原样保留，未弱化任何断言。故「未放宽既有断言」成立。
- **未使用真实外部服务**：三个变更文件无 `net/`、`http`、`os/exec`、`Listen`、`localhost`、`127.0.0.1` 等真实外部服务调用；`util_test.go` 中的 `net/netip` 为标准库导入（预存在，用于 netip.Addr 值比较），非外部服务。回归测试仅使用标准库 + reflect + 内存数据。

## 5. 回归覆盖与兼容性（REQ-1/2/3/5/8/9/10）

- **int 三路比较**：`TestSortSlicesThreeWay`、`TestSortMapsThreeWay` 分别验证两种 option 接受 `func(T,T) int`；`TestOptions` 新增 `strings.Compare`（`func(string,string) int`）与自定义 `func(int,int) int`（返回 -2/0/3 等非标准值）用例。
- **旧 func(T,T) bool 调用方行为不变**：`SortSlices`/`SortMaps` 的签名分派 switch 先判 `function.Less3` 再判 `function.Less`；`func(T,T) bool` 不满足 `Less3`（Out(0)==bool≠int），必然落入 `Less` 分支，`threeWay=false`，`less()` 仍走 `out.Bool()`、`checkSort()` 按原语义调用；既有 bool 用例全部保留并继续通过。
- **非法签名与类型化 nil 仍被拒**：switch default 与 `vf.IsNil()` 检查覆盖 `func(T) int`、`func(T,T) string`、`(func(T,T) bool)(nil)`、`(func(T,T) int)(nil)`，均 panic `invalid less function`（`TestPanic/SortSlices#01..#04`、`TestPanic/SortMaps#01..#04` 全部 PASS）。
- **SortMaps 展平契约**：`map[K]V → []struct{K,V}` 并按 K 排序保持不变，`cmp.Comparer`/`K.Equal` 键比较机制未破坏（`TestOptions/SortMaps+Comparer` 用例通过）。

## 6. 结论

未发现范围违规、依赖变更或 go.mod 改动；公开 GoDoc 完整覆盖两种签名、负值(<0 不保证 -1)、0 稳定、map 键全序与展平契约/cmp.Comparer 键比较机制、bool 兼容与错误签名/类型化 nil 拒绝说明及兼容示例，仅更新说明不新增功能；无跳过旧用例、无放宽既有断言、无真实外部服务；新增回归覆盖 SortSlices/SortMaps 的 int 三路比较，旧 func(T,T) bool 调用方行为不变，非法签名与类型化 nil 函数仍按原接口规则被拒。rule_review: **passed**。
