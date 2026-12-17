完成。已更新用户可见说明（GoDoc + README），未新增任何功能。

## 变更内容

**`color.go` — 公开 GoDoc**
- `Color.Fprint`（`color.go:248`）与 `Color.Fprintf`（`color.go:291`）的文档改写为三段式，明确契约：
  - 返回的是**实际写入**的字节数与写入错误；
  - 启用颜色时 n 包含设置/复位颜色的 ANSI 序列；禁用颜色时只计格式化内容；
  - 局部写失败时 n 包含失败那次调用的已写字节，且**停止写入后续片段**（不再写剩余部分）。

**`README.md` — 新增小节 `Byte counts returned by Fprint and Fprintf`**
- 说明带颜色时 n 含 ANSI 前缀与复位（附 `len("\x1b[34mtext\x1b[0m")` 例子）、禁用颜色时只计正文（附 `len("text")` 例子）。
- 补充兼容/边界说明：写失败时返回截至（含）该次局部写入的字节数，且不再写剩余片段。

## 本地 review

- 仅改 `color.go` 注释与 `README.md`，无实现、依赖或公开/低阶签名变更。
- `color.go`、`color_test.go` 均通过 `gofmt -l` 校验。

## 测试命令与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.005s
```

本轮仅 review 与 UT，未执行编译/部署/功能/AB/CD。