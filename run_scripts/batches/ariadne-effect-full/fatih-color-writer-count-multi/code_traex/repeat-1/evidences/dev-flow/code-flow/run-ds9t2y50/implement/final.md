完成

`implement` 阶段已核验通过并落盘最小结果。

- 需求落实：`Color.Fprint`/`Print`/`Fprintf`/`Printf` 颜色启用时 `n = 前缀 + 正文 + 复位`（`\x1b[0m` 4 字节），禁用时 `n = 正文`；输出字节序列不变，公开方法签名与依赖未改。仅改动 `color.go` 写入方法体/GoDoc 与 `color_test.go`（`TestColorWriteCount`）。
- 本地 review：仅允许路径变更，无越界改动，`gofmt`/`go vet` 通过。
- UT：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` → 退出码 0，`ok github.com/fatih/color`；命令、退出码与结果已保存到 `implementation.json` 与 `logs/implement.log`。
- 快照：`source/test/review` 三项 ID 与既有实现记录一致（`23a0fa5e…`/`2751058d…`/`3e4398bd…`），已写入 `source.json`。
- 门禁四项全部 passed，已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。