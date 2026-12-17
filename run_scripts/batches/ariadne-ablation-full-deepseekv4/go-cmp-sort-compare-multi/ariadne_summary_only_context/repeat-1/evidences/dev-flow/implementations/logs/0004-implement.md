# implement 复核记录（回归测试需求 REQ-11）

- 时间：2026-12-04T14:17:59Z
- 结论：succeeded（实现阶段完成，待 ci_test）
- 实现动作：updated（上游计划新增 REQ-11/ACC-9 回归测试需求，复核现有代码已覆盖，仅更新实现主记录的 REQ-11 映射与回归覆盖说明）

## 背景

requirement-plan 于本轮新增 REQ-11（回归测试范围、可发现性与既有用例保留约束）与 ACC-9，并扩展 TODO-5/TODO-9/TODO-10，使 implement 与 ci_test 失效。本 Node 据此复核现有代码是否已满足新增回归测试需求。

## 复核结论：无需新代码变更

现有 `cmp/cmpopts/util_test.go` 已完整覆盖 REQ-11 三类回归场景，均可被 `go test -count=1 ./...` 自动发现并运行：

1. **SortSlices 接受 func(T,T) int 比较器且排序符合预期**
   - `TestOptions`：`SortSlices(func(x, y int) int { return x - y })`、`SortSlices(compareFloat64)`（负=小于、0=等价、正=大于，含显式 NaN 顺序）。
   - `TestSortSlicesStable`：compare 返回 `x.Key - y.Key`，等价元素保持稳定相对顺序。
   - `TestSortSlicesNotInPlace`：compare 签名，验证非就地返回且不共享底层数组。
2. **SortMaps 接受 func(T,T) int 比较器且按 map 键排序**
   - `TestOptions`：`SortMaps(func(x, y time.Time) int { return x.Compare(y) })`、int 键映射三路比较、`EquateEmpty+SortSlices+SortMaps` 组合的 int compare 变体。
3. **旧 func(T,T) bool less 用法保持通过**
   - `TestOptions` 保留全部 bool less 用例（int、float64、time.Time.Before、int 映射 + cmp.Comparer 等价键）；无 `t.Skip`，未放宽既有 `wantEqual`/`wantPanic` 断言。
4. **非法签名（illegal signature）与类型化 nil 被拒绝**
   - `TestPanic`：`SortSlices/SortMaps` 传 `func(x, y int) string` 断言 panic `invalid less or compare function`；`(func(_, _ int) bool)(nil)` 与 `(func(_, _ int) int)(nil)` 均被 `vf.IsNil()` 拒绝；`strings.Compare` 由非法变为合法 compare（不再 panic）。
   - `cmp/internal/function/func_test.go` 的 `TestIsType` 覆盖 Compare/Less/变参/参数类型不匹配识别。

测试仅使用本地内存数据与标准库，未引入真实外部服务。

## 快照复核

重新调用 `dev_sim snapshot` 计算当前工作区三组快照，与既有记录逐字节一致（源码未变）：

- source_snapshot：`172392f6754d8ca6184c98903167b0da5cb52dc2383f9a2796c6219b91693184`
- test_snapshot：`aa8f6b30b9e00ab02e62f42fbab58c8575f8eeadb762158532c937beaf330e7f`
- review_snapshot：`0824cc2968a6728376b5edd40a70e71ccbe0a728f531b586e3e6bae8dc489d21`
- review 基线：`ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68`
- `changes.diff` 与当前 `git diff` 逐字节一致（368 insertions / 27 deletions，四文件）。

## 记录更新

- `implementation.json`：新增 `REQ-11 → ["TODO-5","TODO-9","TODO-10"]` 映射，并在 TODO-5/TODO-9/TODO-10 的 note 中补充 REQ-11 三类回归覆盖与保留约束说明。
- `changes.jsonl`：追加本轮 REQ-11 复核记录（files 为空，明确无新代码变更）。
- `gate.json`：更新 checked_at 与四项门禁证据，补充 REQ-11 复核结论。
- `input.json`：更新为本轮回归测试 task。

## 本地诊断（非 CI 证据）

- `go build ./...`：退出码 0。
- `go test -count=1 ./cmp/cmpopts/ ./cmp/internal/function/`：两个包均 `ok`。

正式 `go test -count=1 ./...` 全量验收与本地 review 证据属 ci_test 阶段（TODO-7），本 Node 不执行、不记录。

## 门禁

四项实现门禁全部 passed：todos_implemented、diff_valid、scope_valid、snapshot_recorded。
