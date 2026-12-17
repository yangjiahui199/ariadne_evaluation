本轮完成。将相同计数规则扩展到 `Color.Fprintf`。

## 变更内容

**`color.go`**
- 重写 `Fprintf`（`color.go:286`）：复用 `countWriter`，与 `Fprint` 一致——通过包装 Writer 累计前缀、格式化正文、复位序列的真实写入字节，defer 中回填命名返回值 `n`，并在 defer 中照常写出复位序列。
- 更新 `Fprintf` 公开 GoDoc，说明 `n` 计入前导颜色序列与尾部复位序列，禁用颜色时只计格式化输出字节。
- 更新 `countWriter` 注释，说明其同时服务于 `Fprint` 与 `Fprintf`。

**`color_test.go`**
- 新增 `TestColor_Fprintf_Count`：覆盖「有颜色」与「禁用颜色」两种路径，使用复杂格式 `"%s: %d %s"` 与 UTF-8 内容（`"héllo"`、`"世界"`），断言返回 `n` 等于**字节**长度（`len`）而非字符数，并校验输出内容保持格式化结果。

## 本地 review 结论

- 写入路径与字节内容不变：`SetWriter → 格式化正文 → UnsetWriter`，复位仍由 defer 保证；仅改变返回的 `n`。
- UTF-8 按字节计：`len(body)` 直接取字符串字节长度，`héllo`（6 字节）+ `世界`（6 字节）等非 ASCII 内容按真实字节计入，不按 rune 数。
- 未改动低阶公开方法签名，未改依赖，未碰 `go.mod`/`go.sum`。
- `gofmt -l` 无输出，格式干净。

## 测试命令与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 退出码：`0`
- 结果：`ok  github.com/fatih/color  0.004s`