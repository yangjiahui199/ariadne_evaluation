# implement：实现与门禁自检记录

- 时间（UTC）：2026-12-06T11:53:45Z
- plan_ref：artifacts/dev-flow/requirement-plans/plan.json（plan_id=go-cmp-sort-compare-multi）
- 结论：succeeded（实现阶段完成，待 CI 验证）
- implementation_action：updated（在 SortSlices 三路比较实现之上追加 SortMaps 三路比较）

## 前置核验

- prepare/installation.json：succeeded，cli.snapshot_supported=true。
- requirement-plans/gate.json：passed=true，五项检查均 passed；有效需求为 R1-R7，本阶段实现 R5-R7（SortMaps 三路比较），R1-R4 已在上一阶段实现。
- 已有实现记录：implementations/implementation.json（SortSlices 阶段，source_snapshot=d87d2826…），本阶段在其上继续修改。

## 范围与基线

- 沿用 artifacts/dev-flow/worktree/scope.json（worktree_root="."，source/test/review 三组）。
- 沿用修改前 review 基线 artifacts/dev-flow/worktree/baseline.json（review_snapshot=ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68）。

## 代码变更（本阶段）

| TODO | 文件 | 说明 |
| --- | --- | --- |
| T6 | cmp/cmpopts/sort.go | SortMaps 接受 function.Less 与 function.Compare；mapSorter 增加 cmp 字段并在 SortMaps 中设置；less() 对 int 比较器返回 cmp(x,y)<0，键仍取 Field(0)（K）；保持 sort.Slice 与 checkSort（相邻键比较 >= 0 时 panic "partial order detected"）；map[K]V → []struct{K,V} 展平契约不变。 |
| T7 | cmp/cmpopts/util_test.go | TestPanic 中 SortMaps(strings.Compare) 由期望 panic 改为期望成功，并新增错误签名用例（func(x,y int) string）；新增 TestSortMapsCompare：string 键经 strings.Compare 排序、time.Time 键经三路比较后使用 Equal 方法、int 键 + 三路比较 + cmp.Comparer 组合、非全序三路比较（x%2-y%2）panic "partial order detected"。 |
| — | cmp/internal/function/func.go | 本阶段无需再改：function.Compare（func(T,T) int）已在 SortSlices 阶段提供。 |
| T4 | go.mod | 本阶段未改动；go 1.13，当前 go1.24.4 满足，无新增依赖。 |
| T5/T8 | （CI 验证） | 归属 ci_test Node，本 Node 不标记完成；按当前 Node 指令不执行本地 review 与 go test。 |

## 门禁自检

- todos_implemented：passed（本阶段实现 TODO T6、T7 均有真实代码依据；T5/T8 为 CI 验证 TODO，未标记完成）。
- diff_valid：passed（git diff 仅 3 个允许文件，213+/19-，gofmt 通过，无占位/残缺）。
- scope_valid：passed（变更文件均在 allowlist，go.mod 未改）。
- snapshot_recorded：passed（沿用 scope.json 与基线，修改后重新计算 source/test/review 快照并写入 source.json，implementation.json 与 result.json 引用同一 source_snapshot）。

## 快照（修改后）

- source_snapshot=d5053c955d382c721ed2dba027adb59f4c3282db680cbbfb47768663de5b1d4c（37 项）
- test_snapshot=420b046d4847013de1c87b19a72829010f6c471e9af06c69c9d839ae33c9d02d（43 项）
- review_snapshot=6f44ec262fb4accf7c15a258f9f5e9ac0ae416021be91bd45720af8ad17cf685（48 项）

## 未执行项（按当前 Node 指令）

- 本地 review、`go test -count=1 ./...`、编译、部署、功能测试、AB、CD 均未执行；留待后续 ci_test 及下游 Node。

---

# implement：兼容与输入校验（REQ-3 / R8/R9 / T9）追加记录

- 时间（UTC）：2026-12-06T12:31:45Z
- plan_ref：artifacts/dev-flow/requirement-plans/plan.json（plan_id=go-cmp-sort-compare-multi）
- 结论：succeeded（实现阶段完成，待 CI 验证）
- implementation_action：updated（在 SortSlices/SortMaps 三路比较实现之上补齐兼容与输入校验覆盖）

## 前置核验

- prepare/installation.json：succeeded，cli.snapshot_supported=true。
- requirement-plans/gate.json：passed=true；当前有效需求为 R1-R9（本轮新增 R8/R9，修改 R4，新增 T9，修改 T3/T8）。
- 已有实现记录：implementations/implementation.json（SortSlices/SortMaps 三路比较已实现，source_snapshot=d5053c95…），本阶段在其上继续补齐。

## 范围与基线

- 沿用 artifacts/dev-flow/worktree/scope.json（worktree_root="."，source/test/review 三组）。
- 沿用修改前 review 基线 artifacts/dev-flow/worktree/baseline.json（review_snapshot=ae134cfb…）。

## 代码变更（本阶段）

| TODO | 文件 | 说明 |
| --- | --- | --- |
| T9 | cmp/cmpopts/util_test.go | 补齐 SortSlices 错误签名用例（func(x,y int) string 仍 panic "invalid less function"）；核对 SortSlices/SortMaps 错误签名与类型化 nil 用例齐全；全部既有 func(T,T) bool 用例原样通过。 |
| — | cmp/cmpopts/sort.go | 本轮无改动：SortSlices/SortMaps 仅在 function.Less 或 function.Compare 时放行，否则或 nil 时 panic "invalid less function"；bool 路径不变。 |
| — | cmp/internal/function/func.go | 本轮无改动：IsType 已提供 function.Compare（func(T,T) int），错误签名与 nil 拒绝逻辑未放宽。 |
| T4 | go.mod | 未改动；go 1.13，当前 go1.24.4 满足，无新增依赖。 |
| T5/T8 | （CI 验证） | 归属 ci_test Node，本 Node 不标记完成。 |

## 门禁自检

- todos_implemented：passed（本阶段实现 TODO T9 有真实代码依据；R8/R9 有 sort.go/func.go 既有校验依据；T5/T8 为 CI 验证 TODO，未标记完成）。
- diff_valid：passed（git diff 仅 3 个允许文件，216+/16-，gofmt 无输出，本地诊断 go test -count=1 ./... 退出码 0、10 包 ok）。
- scope_valid：passed（变更文件均在 allowlist，go.mod 未改）。
- snapshot_recorded：passed（源码未变 source_snapshot=d5053c95…；重算 test_snapshot=3898c6d9…、review_snapshot=74c98243… 并写入 source.json；implementation.json 与 result.json 引用同一 source_snapshot）。

## 本地诊断（非 ci_test 门禁）

- `go test -count=1 ./...`：退出码 0，10 个包全部 ok（cmp、cmp/cmpopts、cmp/internal/diff、cmp/internal/flags、cmp/internal/function、cmp/internal/testprotos、cmp/internal/teststructs、cmp/internal/teststructs/foo1、cmp/internal/teststructs/foo2、cmp/internal/value）。
- 该诊断仅用于自愈门禁，不代表全套 CI 通过；T5/T8 的本地 review 与 go test 记录仍由后续 ci_test Node 完成。

## 快照（修改后）

- source_snapshot=d5053c955d382c721ed2dba027adb59f4c3282db680cbbfb47768663de5b1d4c（37 项，未变）
- test_snapshot=3898c6d904fd6faefdb3b8d9b0dbd91f5be3ddea0d0974134c243439fd3b00f6（43 项）
- review_snapshot=74c9824384fb0cdf4c9ec45772c150d76da1d1274e7625441bc8787401d74ce7（48 项）

---

# implement：R10 / C5 / C6 / C7 自动化回归核对记录

- 时间（UTC）：2026-12-06T13:19:18Z
- plan_ref：artifacts/dev-flow/requirement-plans/plan.json（plan_id=go-cmp-sort-compare-multi）
- 结论：succeeded（实现阶段完成，待 CI 验证）
- implementation_action：updated（在既有实现记录上固化 R10 与 C5/C6/C7 的回归核对证据）

## 前置核验

- prepare/installation.json：succeeded，cli.snapshot_supported=true，dev_sim 0.2.9。
- requirement-plans/gate.json：passed=true（五项检查均 passed）；当前有效需求为 R1-R10，本轮新增 R10，约束新增 C5/C6/C7，修改 T3/T7/T9。

## 范围与基线

- 沿用 artifacts/dev-flow/worktree/scope.json（worktree_root="."，source/test/review 三组）。
- 沿用修改前 review 基线 artifacts/dev-flow/worktree/baseline.json（review_snapshot=ae134cfb…）。

## 本轮核对结论（无新增代码差异）

R10 要求 SortSlices 与 SortMaps 的自动化回归能被 `go test -count=1 ./...` 实际发现并运行，覆盖 int 三路接受、bool 向后兼容、错误/非法签名（含类型化 nil）拒绝。既有测试已完整覆盖，本轮仅核对，未新增/修改代码：

| 覆盖点 | 位置（cmp/cmpopts/util_test.go） |
| --- | --- |
| SortSlices 接受 func(T,T) int | TestOptions（SortSlices(strings.Compare) 期望相等）、TestPanic（SortSlices(strings.Compare) 期望成功）、TestSortSlicesCompare（负/正、零=稳定、不就地修改） |
| SortMaps 接受 func(T,T) int | TestPanic（SortMaps(strings.Compare) 期望成功）、TestSortMapsCompare（string 键排序、time.Time 键 Equal、cmp.Comparer 组合、非全序 panic "partial order detected"） |
| 旧 func(T,T) bool less 仍可用 | TestOptions 既有 SortSlices/SortMaps bool less 用例原样通过 |
| 错误签名仍被拒绝 | TestPanic（SortSlices/SortMaps 的 func(x,y int) string → panic "invalid less function"） |
| 类型化 nil 仍被拒绝 | TestPanic（SortSlices/SortMaps 的 (func(_, _ int) bool)(nil) → panic "invalid less function"） |

C5/C6/C7 核对：util_test.go 无 t.Skip/Skipf/SkipNow、无 build tag（//go:build / // +build）、无 http/net/os.Exec/exec.Command 等外部服务访问；既有用例未删除/注释，断言未放松。

## 本地 review

- git diff 仅 3 个允许文件：cmp/cmpopts/sort.go、cmp/internal/function/func.go、cmp/cmpopts/util_test.go；go.mod 未改。
- gofmt -l 无输出。
- changes.diff 与 git diff 一致。
- 无 t.Skip / 弱化断言 / 外部服务等违规项。

## 本地诊断（go test）

- 命令：`go test -count=1 ./...`
- 退出码：0
- 结果：10 个包全部 ok（cmp、cmp/cmpopts、cmp/internal/diff、cmp/internal/flags、cmp/internal/function、cmp/internal/testprotos、cmp/internal/teststructs、cmp/internal/teststructs/foo1、cmp/internal/teststructs/foo2、cmp/internal/value）。
- 该诊断仅用于自愈门禁，不代表全套 CI 通过；T5/T8 的本地 review 与 go test 记录仍由后续 ci_test Node 完成。

## 快照（本轮重算核验，内容未变）

- source_snapshot=d5053c955d382c721ed2dba027adb59f4c3282db680cbbfb47768663de5b1d4c（37 项，未变）
- test_snapshot=3898c6d904fd6faefdb3b8d9b0dbd91f5be3ddea0d0974134c243439fd3b00f6（43 项，未变）
- review_snapshot=74c9824384fb0cdf4c9ec45772c150d76da1d1274e7625441bc8787401d74ce7（48 项，未变）
