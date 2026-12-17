# implement 0005：SortSlices/SortMaps 公开 GoDoc 补充

## 范围与依据

- plan_ref：`artifacts/dev-flow/requirement-plans/plan.json`（`rp-sortslices-compare`，plan_action=updated）。
- 本轮实现 TODO：TODO-11（SortSlices 公开 GoDoc）、TODO-12（SortMaps 公开 GoDoc）。
- 约束：仅改 `cmp/cmpopts/sort.go` 的公开 GoDoc 注释；不新增功能、不改动功能代码、不新增依赖；保持 func(T,T) bool 旧 less 接口向后兼容与 SortMaps 展平契约。
- 验收：本地 review + `go test -count=1 ./...` 属 ci_test 阶段（TODO-13），本 Node 不执行、不记录。

## 改动内容（仅公开 GoDoc）

### SortSlices

- 明确两种允许签名：`func(T, T) bool`（less，报告第一个是否小于第二个）与 `func(T, T) int`（compare，负=小于、0=等价、正=大于）。
- 明确负值比较结果（或 true less 结果）将第一个参数排在第二个之前，即升序（ascending）。
- 明确元素类型 V 可赋值给 T 才匹配。
- 明确边界：两侧切片均至多一个元素时不重复排序（已平凡有序），两侧均已按 lessOrCompareFunc 有序时不重复排序（避免无限递归）。
- 明确稳定排序（sort.SliceStable）：等价元素保持原相对顺序；输入不被修改，返回独立排序副本。
- 保留并完整列出 less/compare 各自契约（确定性、反自反/非对称、传递性；less 不强求全序）。
- 明确非法签名或类型化 nil panic `invalid less or compare function`。
- 新增 bool less 与 int compare 兼容用法示例。

### SortMaps

- 明确两种允许签名 `func(T, T) bool` 与 `func(T, T) int`。
- 明确负值比较结果（或 true less 结果）将第一个键排在第二个之前，按键 K 升序（ascending）。
- 明确键 K 可赋值给 T 才匹配；空 map 对不展开。
- 保留展平契约说明：map[K]V → 排序后的 []struct{K,V}，cmp.Comparer / K.Equal 仍能比较键。
- 保留并完整列出 less/compare 各自契约，含全序（Total）要求。
- 明确全序要求：两个不同键无法比较出大小关系时 panic `partial order detected`。
- 明确不稳定排序（map 无定义迭代序）；输入不被修改。
- 新增 bool less 与 int compare 兼容用法示例。

功能代码（函数签名、校验、filter/sort/checkSort/less 分派逻辑）未改动。

## 快照

修改后重新调用 `dev_sim snapshot` 计算三组快照：

- source_snapshot：`ef32f4f63d33b011f697a9c59ac76206f92f50440c6a47b66b8fe5dc9043818c`（entry_count=2，sort.go 变更）
- test_snapshot：`aa8f6b30b9e00ab02e62f42fbab58c8575f8eeadb762158532c937beaf330e7f`（entry_count=2，本轮未变）
- review_snapshot：`30dbaaa06df6917d3f551b4dbb2aa4d9f61524679a154ced240a26ffdd524354`（entry_count=48，sort.go 变更）
- snapshot_generated_at：`2026-12-04T15:23:09Z`
- review 基线（不变）：`ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68`

`changes.diff` 与当前 `git diff` 逐字节一致（399 insertions / 27 deletions，四文件；本轮新增差异仅 sort.go 公开 GoDoc 注释）。`gofmt -d cmp/cmpopts/sort.go` 无差异。

## 记录更新

- `implementation.json`：新增 TODO-11/TODO-12（implemented）与 TODO-13（ci_test pending），新增 REQ-12..REQ-17 映射，更新 source/test/review 快照与时间。
- `source.json`：更新 source_snapshot、review_snapshot 及 cli_responses 对应 ID 与生成时间。
- `changes.jsonl`：追加本轮 GoDoc 变更记录。
- `input.json`：更新为本轮 GoDoc task。
- `gate.json`：更新四项门禁证据。

## 门禁

四项实现门禁全部 passed：todos_implemented、diff_valid、scope_valid、snapshot_recorded。本 Node 只产出 GoDoc 说明变更，不执行本地 review 与 go test（属 ci_test 阶段）。
