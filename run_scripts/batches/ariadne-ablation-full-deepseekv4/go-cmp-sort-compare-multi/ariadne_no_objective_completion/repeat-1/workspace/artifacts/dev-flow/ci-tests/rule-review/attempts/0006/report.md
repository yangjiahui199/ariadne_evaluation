# Rule Review Report — attempt 0006（复核累计交付）

- status: passed
- reviewed files: cmp/cmpopts/sort.go, cmp/internal/function/func.go, cmp/cmpopts/util_test.go
- baseline_snapshot: ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68（复用，代码未变化）
- review_snapshot: 3cefd0ccd2996b3e4aeda002bee926b31008d62862f2e89d9c595abc7802803f（复用，代码未变化）
- reverified_at: 2026-12-05T10:27:21Z

本次为累计交付复核，逐项核对实现产物与有效需求计划（plan.json）的一致性。工作区代码自上一轮 attempt 0005 以来无任何变化（`git status` 仍仅 3 个已跟踪文件被修改，`git diff` 内容与 implementation.json 记录一致），故复用上一轮基线/审查快照，仅对失效项重验。

## 1. 改动范围（REQ-6 / ACC-7）

`git diff` 命中的已跟踪文件仅 3 个，全部落在 plan.json `allowed_paths`：
- `cmp/cmpopts/sort.go` ✓（业务实现与公开 GoDoc 更新）
- `cmp/internal/function/func.go` ✓（`func(T,T) int` 类型识别 `Less3`）
- `cmp/cmpopts/util_test.go` ✓（回归测试）

未触碰任何 forbidden_paths；无新增/删除文件；`go.mod` 与 `go.sum`（仓库本无 go.sum）均未改动。

## 2. 逐项功能语义核验（REQ-1/2/3/4/5/8/9/10）

| 验收项 | 实现位置 | 核验结论 |
| --- | --- | --- |
| 两种允许签名 `func(T,T) bool` 与 `func(T,T) int` | `function.Less`/`function.Less3`（`func.go:31-32,55-58`）；`sort.go` 中 `switch { case Less3; case Less; default: panic }` | ✓ |
| int 负值表示小于、不保证恰好 -1 | `less()` 三路分支 `out.Int() < 0`（`sort.go:115-117,216-218`）；测试用 -2/3 等非标准值验证 | ✓ |
| 切片比较返回零保持相对顺序（稳定） | `sort.SliceStable`（`sort.go:92`）；`TestSortSlicesThreeWay` 用相等 key 验证稳定顺序 | ✓ |
| map 键形成全序 | `SortMaps` GoDoc 明确「distinct keys must compare non-zero」；bool 模式 `checkSort` 仍做 total order 检查，三路模式按 ACC-10 跳过 partial order panic | ✓ |
| 不改变 map 展平契约 `map[K]V → []struct{K,V}` 且保留 `cmp.Comparer`/`K.Equal` 键比较机制 | `mapSorter.sort` 仍用 `reflect.StructOf{K,V}` + `MapKeys` 展平并按 K 排序（`sort.go:187-205`）；`TestOptions/SortMaps+Comparer` 用例通过 | ✓ |
| 旧 `func(T,T) bool` 调用方不受影响 | 签名分派先判 `Less3`（Out(0)==int）再判 `Less`（Out(0)==bool），`func(T,T) bool` 必入 `Less` 分支且 `threeWay=false`，`less()` 走 `out.Bool()`、`checkSort()` 原语义保留 | ✓ |
| 错误签名与类型化 nil 仍按原接口规则拒绝 | switch default + `vf.IsNil()` 检查覆盖 `func(T) int`、`func(T,T) string`、`(func(T,T) bool)(nil)`、`(func(T,T) int)(nil)`，均 panic `invalid less function` | ✓ |
| 不就地修改原输入 | `sort()` 先拷贝 src 到 dst 再排序返回 dst（`sort.go:86-97,187-205`）；测试用 `reflect.DeepEqual` 校验输入不变 | ✓ |

## 3. 公开 GoDoc 一致性核验（REQ-12 / ACC-15/16/17）

`cmp/cmpopts/sort.go` 中 `SortSlices` 与 `SortMaps` 的公开 GoDoc 与上述行为一致：
- 声明两种合法签名「func(T, T) bool or func(T, T) int」。
- int 模式「any negative value means x < y (it need not be exactly -1)」、正值大于、0 相等。
- 相等元素「maintain their original relative order」；输入不被就地修改、返回新切片、排序稳定。
- `SortMaps` 声明键须形成全序（distinct keys must compare non-zero）、保持展平契约并保留 `cmp.Comparer`/`K.Equal` 键比较机制。
- 声明旧 `func(T,T) bool` 调用方继续可用，并给出 bool 与 int 兼容示例。
- 声明错误签名与类型化 nil 函数 panic `invalid less function` 拒绝。

仅更新说明与兼容示例，未新增功能（可执行逻辑变更均为三路分派与 `less`/`sort`/`checkSort` 适配，属 REQ 要求的功能实现）。

## 4. 未跳过旧用例 / 未放宽既有断言 / 未使用真实外部服务（REQ-11 / ACC-14）

- `cmp/cmpopts/util_test.go` 无 `t.Skip`/`t.Skipf`，无 `//go:build`/`// +build` 排除；既有 `TestOptions`/`TestPanic` 用例全部保留并可由 `go test -count=1 ./...` 发现并运行（见 unit-test 0006 verbose 输出）。
- `TestPanic` 中仅 `SortSlices(strings.Compare)`/`SortMaps(strings.Compare)` 由「错误签名 panic」改为「合法三路比较」，为 ACC-6/ACC-13 明确要求；同时保留并新增 `func(T) int`、`func(T,T) string` 错误签名与两种签名类型化 nil 的 panic 负向覆盖，未弱化任何既有断言。
- 三个变更文件无真实外部服务调用（无 net/http、os/exec、Listen 等），回归仅用标准库 + reflect + 内存数据。

## 5. 结论

未发现范围违规、依赖变更或 go.mod 改动；实现与公开 GoDoc 与需求计划逐项一致；未跳过旧用例、未放宽既有断言、未使用真实外部服务。rule_review: **passed**。
