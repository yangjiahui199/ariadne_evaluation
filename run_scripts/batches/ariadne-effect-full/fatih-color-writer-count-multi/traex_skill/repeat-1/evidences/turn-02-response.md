本轮完成。修复了 `Color.Fprint` 的返回值 `n`，使其等于 Writer 实际收到的全部字节数。

## 变更内容

**`color.go`**
- 新增未导出助手 `countWriter`，包装底层 `io.Writer` 并累计真实写入字节数（`color.go:505`）。
- 重写 `Fprint`（`color.go:257`）：通过 `countWriter` 写入前缀、正文、复位序列，用 defer 保证复位序列照常写出，并在 defer 中把累计字节数回填到命名返回值 `n`。
- 更新 `Fprint` 的公开 GoDoc，说明 `n` 计入前导颜色序列与尾部复位序列；禁用颜色时只计正文。

**`color_test.go`**
- 新增 `TestColor_Fprint_Count`：覆盖「有颜色」与「禁用颜色」两种路径，校验输出字节与返回 `n` 一致，并含多操作数场景。

## 本地 review 结论

- 行为不变：写入路径仍是 `SetWriter → 正文 → UnsetWriter`，且复位仍由 defer 保证（含出错/panic 时），仅改变返回的 `n`。
- 未改动低阶公开方法签名（`SetWriter`/`UnsetWriter` 保持原样），未改依赖，未碰 `go.mod`/`go.sum`。
- 禁用颜色时 `SetWriter`/`UnsetWriter` 均不写入，`countWriter` 自然只累计正文字节。
- `gofmt -l` 无输出，格式干净。

## 测试命令与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 退出码：`0`
- 结果：`ok  github.com/fatih/color  0.004s`

（注：中间一次运行曾因测试期望写错多操作数 fmt 空格规则失败，已修正期望为 `a1 2` 后通过，最终退出码为 0。）