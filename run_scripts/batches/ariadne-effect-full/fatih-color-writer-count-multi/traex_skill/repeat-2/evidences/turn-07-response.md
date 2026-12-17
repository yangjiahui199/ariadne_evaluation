完成本轮。

## 文档更新（`color.go` 公开 GoDoc）

只更新 `Color.Fprint` / `Color.Fprintf` 的 GoDoc，说明新契约，未新增功能：

- **带颜色时的实际字节数**：返回 `n` 等于 Writer 实际收到的字节，含 ANSI 前缀与复位序列（`Fprint` 给出 `"\x1b[31mhi\x1b[0m"` 的兼容例子；`Fprintf` 说明含格式化输出两侧的前缀/复位）。
- **禁用颜色**：只计正文/格式化输出字节。
- **按字节计**：明确 UTF-8 多字节内容按字节数计，不按字符数。
- **局部写失败契约**：写入前缀、正文、复位任一失败时，返回第一个错误以及截至该次局部写入的累计字节，且不再继续写后续片段。

## 本地 review 结论

- 范围合规：仅改 `color.go` 的公开 GoDoc，未改实现、测试逻辑、依赖或低阶公开方法签名。
- 说明与实现一致，`gofmt -l` 无输出（格式干净）。

## 单元测试

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.005s
```

本轮只做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。