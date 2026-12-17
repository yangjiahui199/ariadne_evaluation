完成。

本轮（task#7，implement 阶段）已按 dev_flow/implement 执行：

- **前置核验**：读取 `artifacts/dev-flow/requirement-plans/plan.json`，门禁全 passed，本 task 对应新增 REQ-IMPL-013 / REQ-POLICY-014 / TODO-IMPL-010 / AC-016 / AC-017。
- **实现**：仅更新 `README.md` 的 "Decoding Structs to Maps" 段落，补充带 `mapstructure` 标签的非 nil 指针被解码为嵌套 Map 的完整代码示例，并显式区分 nil（保持 nil 不 panic）、无相应标签指针（`*Legacy`、`*int`）、时间叶类型（`*time.Time`）三类边界。未改动解码逻辑、测试文件或依赖。
- **review + UT**：`go test -count=1 ./...` 退出码 0（`ok github.com/mitchellh/mapstructure 0.010s`）。
- **快照**：重算三组快照，review 快照更新为 `bf26654d…1eb3`，写入 `source.json`；更新 `implementation.json`、`gate.json`（四项 all_passed）、`changes.diff`、`changes.jsonl`、`input.json` 与日志。
- **发布结果**：已写入固定文件 `artifacts/dev-flow/implementations/result.json` 为 `{"conclusion": "succeeded"}`。