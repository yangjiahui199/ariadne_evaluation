完成本轮。

## 改动（`color.go` 的 `Color.Fprintf`）

`color.go:293` — 将 `Fprintf` 采用与上一轮 `Fprint` 相同的计数逻辑：

- **禁用颜色**：`return fmt.Fprintf(w, format, a...)`，只计格式化正文字节。
- **启用颜色**：依次写前缀 `c.format()`、`fmt.Fprintf` 的格式化内容、复位 `\x1b[0m`，每一步累加真实写入的 `n`；任一写错误立即返回并停止后续写入。

格式化内容保留不变（仍是 `fmt.Fprintf(w, format, a...)`），UTF-8 多字节按 `fmt` 返回的字节数计，不按字符数。

## 本地 review 结论

- 范围合规：仅改 `color.go` 的写入方法 `Fprintf`，未动依赖（`go.mod`/`go.sum`）、未改低阶公开方法签名（`SetWriter`/`UnsetWriter` 原样保留）。
- 行为正确：有色时 `n == Writer` 实际收到的字节（前缀+格式化正文+复位）；无色时 `n ==` 格式化正文字节。
- 字节流与原版一致（前缀 `fmt.Fprint(w, c.format())`、复位 `fmt.Fprintf(w, "%s[%dm", escape, Reset)`）。

## 单元测试

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.004s
```

另外用验收契约一致的临时用例验证了 `Fprintf`（有色 `%s=%02d` + UTF-8「水」，断言 `n == b.Len()` 且 `n > len("水=03")`）与 `Fprint`，均通过；临时文件已删除，工作区仅保留 `color.go` 改动。

本轮只做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。