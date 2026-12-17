完成。

本轮 implement 阶段已执行完毕：

- **代码变更**：`cmp/cmpopts/sort.go` 将 `SortMaps` 从 `func(T,T) bool` 改为三路比较 `func(T,T) int`（校验 `function.Less`→`function.Compare`），新增 `compare()` 返回 int、`less()=compare<0`，`checkSort` 在 `compare>=0`（不同键相等或排序非严格递增）时 panic，doc 注释更新为三路约定，仍按键 K 排序并展平为 `[]struct{K,V}`，`cmp.Comparer`/`K.Equal` 机制不变。
- **测试迁移**：`cmp/cmpopts/util_test.go` 将 SortMaps 布尔调用方迁移为三路比较（含 `cmp.Comparer` 用例与 panic 用例），并翻转 `TestPanic` 中 SortMaps 断言。`func.go` 的 `Compare/ttiFunc` 为上轮已就位，本轮复用未改。
- **review + UT**：`go test -count=1 ./...` 退出码 0（ok cmp、cmp/cmpopts、cmp/internal/diff、function、value 等），命令/退出码/结果已保存。
- **快照与产物**：source/test/review 快照（`06989bcd…`/`a70e5d00…`/`c77e9bf0…`）及 `source.json`、`implementation.json`（action=updated）、`gate.json`、`changes.jsonl`、`changes.diff`、日志均已更新。
- **发布**：`artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。