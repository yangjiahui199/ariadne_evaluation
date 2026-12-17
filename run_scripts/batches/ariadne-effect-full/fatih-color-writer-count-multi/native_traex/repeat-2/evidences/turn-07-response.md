完成本轮。

## 变更内容

**`color.go`（公开 GoDoc）** — 更新 `Color.Fprint` / `Color.Fprintf` 的文档注释，补充：

- 返回的字节数是 Writer 实际收到的字节数，**按字节计而非 rune 数**。
- 启用颜色时计数包含前缀 SGR 序列与尾部复位序列；禁用颜色时只计格式化内容。
- 返回前缀、正文或复位三者中**第一个写入错误**；若该次写入是局部写，返回的 `n` 包含这些字节；一旦写入失败，**不再写后续片段**。

**`README.md`** — 新增「Byte count and write errors (Fprint/Fprintf)」小节，含兼容示例：

- 启用/禁用颜色时 `Fprint` 返回字节数的对比（`"héllo"`：带色 15 字节，禁用 6 字节）。
- 短写 + 错误的 Writer 示例，说明 `n` 只含局部前缀字节、正文与复位被跳过。

仅更新说明，未新增任何功能逻辑。

## 本地 review

`git diff` 已核对：本轮只改 GoDoc 与 README 文档，`color.go` 中除注释外的代码与上轮一致；README 示例中的字节数已核对（前缀 5 + 正文 6 + 复位 4 = 15，禁用时正文 6）。

## 测试命令、退出码与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.004s
```

按约定仅做 review 和 UT，未执行编译、部署、功能测试、AB 或 CD。