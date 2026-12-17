完成。

本轮为 REQ-13 / TODO-13（docs-only 变更），已完成并核验：

- **README.md**（`## Struct to Map` 段）补充了带 `mapstructure` 标签的非 nil 指针解码为嵌套 Map 的具体输入/输出示例（`Backend` 的 `host`/`port` 标签 + `Config.Backend` 指针），并明确区分三类边界：nil 指针（不展开不 panic）、无标签叶结构（不展开）、时间/标量叶类型（`time.Time`/`*time.Time`/`*string`/`*int` 保持叶值）。示例与 `decodeMapFromStruct` 实际实现一致。
- **行为代码未改动**：本轮仅改 `README.md`，`mapstructure.go`、`mapstructure_test.go` 相对上一轮实现记录无变化。
- **review + UT**：本地 review 已保存到 `logs/review.md`；`go test -count=1 ./...` 退出码 0，命令/退出码/结果保存到 `logs/go-test.log`。未执行编译/部署/功能测试/AB/CD。

产物已更新：`implementation.json`、`gate.json`、`source.json`、`changes.diff`、`changes.jsonl`、`input.json`、`logs/`，最终原子写入固定结果文件：

`artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`