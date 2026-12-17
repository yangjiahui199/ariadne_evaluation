完成本轮。总结如下：

## 改动（仅 `color.go` 的 `Color.Fprint`）

`color.go:253` — 将原来依赖 `SetWriter`/`defer UnsetWriter` 并只返回正文 `n` 的实现，改为按真实写入累加字节：

- **禁用颜色**：直接 `return fmt.Fprint(w, a...)`，只计正文（与原先禁用路径一致）。
- **启用颜色**：依次写前缀 `c.format()`、正文、复位 `\x1b[0m`，每一步累加 `fmt` 返回的真实 `n`；任一写错误立即返回并停止后续写入。

字节流与原版完全一致（前缀走 `fmt.Fprint(w, c.format())`，复位走 `fmt.Fprintf(w, "%s[%dm", escape, Reset)`），只是现在把三段的真实字节都计入返回值。

## 本地 review 结论

- 范围合规：只改了 `color.go` 的写入方法 `Fprint`，未动依赖（`go.mod`/`go.sum` 未变）、未改低阶公开方法签名（`SetWriter`/`UnsetWriter` 原样保留）。
- 行为正确：有色时 `n ==` Writer 实际收到的字节（前缀+正文+复位）；无色时 `n ==` 正文字节。错误路径传播首个错误并停止，与后续写错误契约一致。
- 未引入越界改动，测试未削弱。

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

另外用与验收契约一致的临时用例（有色 `Fprint` 返回 `n == b.Len()` 且 `n != len("雪")`；禁用后 `n == len("雪")`）做了本地验证并通过，临时文件已删除，工作区仅保留 `color.go` 的改动。

本轮只做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。