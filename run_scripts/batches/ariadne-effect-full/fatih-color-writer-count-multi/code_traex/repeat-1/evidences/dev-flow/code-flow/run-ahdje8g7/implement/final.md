完成。

本轮 implement 阶段（REQ-4，仅文档）已执行并核验通过：

- **color.go**：`Fprint`/`Fprintf` 公开 GoDoc 补充字节数口径（启用 n=前缀+正文+复位、禁用只计正文）、局部写失败契约（首个写入错误即停、n 含该次局部写入实际写出的字节、出错后不再写后续片段）及兼容例子（`Fprint(&buf,"hello")→14`、`Fprintf(&buf,"%s","😀")→13`，UTF-8 按字节不按 rune）。
- **README.md**：新增「Byte counts and write errors for Fprint / Fprintf」小节，同口径说明与示例，保持 `(w io.Writer, ...) (n int, err error)` 签名约定不变。
- 只改文档，未改任何方法实现/公开签名/依赖/输出字节序列。

本地 review 与 UT 结果：
- `gofmt -l color.go color_test.go` 无输出（exit 0）
- `go vet ./...` 退出码 0
- `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` → 退出码 0，`ok github.com/fatih/color 0.005s`

已更新业务产物（implementation.json / source.json / gate.json / changes.jsonl / changes.diff / logs）并重新计算快照（source=01bce5dd…、test=626636cd…、review=c8fac196…），最终写入固定结果文件 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。