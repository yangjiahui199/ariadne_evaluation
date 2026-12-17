完成。

已执行 `dev_flow/implement` 阶段：

- **前置核验**：prepare 与 requirement-plans 均为 succeeded，plan 中 `REQ-IMPL-005` 及 `TODO-IMPL-001/002/003` 生效。
- **实现**（`mapstructure.go:940` 及 `:996`）：在 `decodeMapFromStruct` 的 tag 处理后、switch 前，对 `reflect.Ptr` 且非 nil 且 `Elem` 为 struct 且 `d.structHasTag` 为真的字段解引用，复用既有 `reflect.Struct` 分支递归生成嵌套 map（内部标签决定键）；新增 `structHasTag` 辅助方法。
- **测试**（`mapstructure_test.go`）：新增 4 个测试覆盖递归成嵌套 map、多级嵌套、nil 指针保持、无标签指针保持、map→struct 反向解码不变。
- **文档**（`README.md`）：新增 “Decoding Structs to Maps” 说明。
- **验证**：本地 review 了实际 diff（仅 3 个允许文件，无 go.mod/go.sum 变更、反向解码未动）；`go test -count=1 ./...` 退出码 0，输出 `ok github.com/mitchellh/mapstructure`。
- **快照与产物**：用 `dev_sim snapshot` 重算三组快照（source/test/review），更新 `implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`logs/implement.log`，并原子写入固定 `result.json`：

```json
{"conclusion": "succeeded"}
```