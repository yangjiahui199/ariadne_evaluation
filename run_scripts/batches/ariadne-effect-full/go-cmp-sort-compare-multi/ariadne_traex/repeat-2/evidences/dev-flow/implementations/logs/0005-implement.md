# implement 实现记录（文档说明更新：SortSlices/SortMaps 公开 GoDoc）

- recorded_at: 2026-11-27T17:56:02Z
- plan_ref: artifacts/dev-flow/requirement-plans/plan.json
- conclusion: succeeded（实现阶段完成，待 CI）
- implementation_action: updated（在现有实现上仅更新 sort.go 公开 GoDoc，无功能或行为变更）

## 变更内容（仅文档，无行为变更）

仅修改 `cmp/cmpopts/sort.go` 中 `SortSlices` 与 `SortMaps` 的公开 GoDoc 注释，落实 REQ-13/REQ-14/REQ-15、AC-16/AC-17/AC-18（TODO-12）：

1. **两种允许签名**：明确写出 `func(T, T) bool`（布尔 less，`less(x, y)` 报告 x 是否排在 y 前）与 `func(T, T) int`（三路比较）两种形式。
2. **三路比较方向**：负值表示 x < y、零表示 x == y、正值表示 x > y；并说明「小于」返回任意负值即可、不保证恰好为 -1。
3. **切片稳定排序**：SortSlices 说明三路比较结果为零（相等）时保持相等元素相对顺序（稳定排序）；既有 bool less 的「非全序时维持相对顺序」说明保留。
4. **map 键全序**：SortMaps 说明比较函数必须在键上形成全序——两个不同键不得比较为零。
5. **map 展平契约与既有 bool less 语义保留**：保留「展平为 []struct{K,V}，cmp.Equal 可结合 cmp.Comparer/K.Equal」与既有 bool less 的 Deterministic/Irreflexive/Transitive/Total 说明。
6. **兼容例子**：为两个选项各补充 bool less 与 `strings.Compare` 三路比较的用法示例。

未改动任何代码逻辑、未新增功能、未改变排序逻辑/稳定性/输入校验/panic/展平契约/cmp.Comparer 机制。

## 本地诊断（非全套 CI，正式 CI 由 ci_test 承担）

- `gofmt -l cmp/cmpopts/sort.go`：无输出（格式正确）。
- `go build ./...`：退出码 0。
- `go vet ./cmp/cmpopts ./cmp/internal/function`：退出码 0（受影响包）。
- `go vet ./...`：退出码 1，仅存在与本轮无关的既有告警（`cmp/internal/value/name_test.go` 的 struct tag、`cmp/compare_test.go` 的 unkeyed fields），均不在本轮变更文件内。
- `go test -count=1 ./...`：退出码 0，全部包 ok（命令、退出码与结果已在本日志记录；正式 CI 结果由 ci_test 落盘到 artifacts/dev-flow/ci-tests/）。

## 范围与依赖

- 本轮变更仅 `cmp/cmpopts/sort.go`（公开 GoDoc 注释），满足 plan.json allowed_paths。
- `go.mod` 未变（`go 1.13`），无新增依赖。
- 未修改 `cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go` 或任何其它文件。

## 快照

- source（本轮改动后）：3eb13dc6a20dd0eb69b78f3bbbdb8c35292b1c78ff367e71efc9d405628cf8d0（2026-11-27T17:55:59Z）
- test（未变）：f45aabf68d041e08a56716f56f1f4cbd0c8acef476c6c0b7778a0992718ad114
- review（本轮改动后）：4e60241ec3090bb3cb8607a388b640b17021359fd89655912e1c3151c4e17a77（2026-11-27T17:55:59Z）
- baseline（沿用不覆盖）：1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0

## 状态

实现阶段 TODO-12 完成；CI 阶段 TODO-13/TODO-14 由 ci_test 节点负责，不在本节点标记完成。旧 ci_test 证据因 source_snapshot 变化而失效（invalidated_nodes=["dev_flow/ci_test"]）。
