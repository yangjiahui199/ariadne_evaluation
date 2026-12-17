本轮完成。更新了用户可见说明（`README.md`），未新增其他功能。

## 变更内容（仅 `README.md`）

在「Use your own output (io.Writer)」之后新增「Byte counts and write errors」小节，说明：

- **带颜色时的实际字节数**：`Fprint`/`Fprintf` 遵循 `io.Writer` 契约，返回的 `n` 是实际写入字节数；启用颜色时 `n` 计入前导颜色序列与尾部复位序列，禁用颜色时只计正文。
- **兼容例子**：给出 `Fprint` 启用/禁用颜色两种情形的代码示例，并注明 `n == 14`（`\x1b[32mhello\x1b[0m`）与 `n == 5`（`hello`）的字节数。
- **局部写失败与停止契约**：写明在前缀、正文或复位任一段写失败时，返回该错误及此前累计字节数（含失败段的部分字节），且不再写后续片段。

`color.go` 中 `Fprint`/`Fprintf` 的公开 GoDoc 已在前几轮覆盖「实际字节数、局部写、停止后续片段」三个要点，本轮无需再改实现或 GoDoc 逻辑。

## 本地 review 结论

- 仅新增文档说明，未改动代码行为、依赖或 `go.mod`/`go.sum`。
- README 示例中的字节数核对无误：`\x1b[32m`(5) + `hello`(5) + `\x1b[0m`(4) = 14；禁用色 `hello` = 5。
- 未跳过旧用例、未放松断言、未引入外部服务。

## 测试命令与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 退出码：`0`
- 结果：`ok  github.com/fatih/color  0.004s`