完成本轮。

## 变更内容

**`color.go`** — 修复 `Color.Fprint` 返回的字节数：

- 新增内部辅助类型 `countingWriter`，包装传入的 `io.Writer` 并累计实际写出的字节数。
- `Fprint` 改为通过 `countingWriter` 依次写入前缀、正文、复位序列，并把累计的总字节数作为返回的 `n`。颜色禁用时前缀/复位不写入，`n` 自然只计正文。
- 保持 `SetWriter`/`UnsetWriter` 的低阶公开签名不变，也未改动模块依赖。

**`color_test.go`** — 新增 `TestColor_Fprint_ByteCount`，覆盖两种情形：

- 启用颜色：`n == len("\x1b[31mfoo\x1b[0m")`（含前缀与复位），且缓冲内容正确。
- 禁用颜色：`n == len("foo")`，只计正文。

测试用 `EnableColor`/`DisableColor` 显式控制颜色开关，不依赖全局 `NoColor` 或测试执行顺序。

## 本地 review

`git diff` 已核对：仅改动 `Fprint` 的写入路径和新增测试，`Fprintf`/`Fprintln` 等未受影响；`countingWriter.Write` 透传底层 `n`/`err` 并累计，不改变错误语义。

## 测试命令、退出码与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

退出码：`0`

结果：
```
ok  	github.com/fatih/color	0.003s
```

按约定仅做 review 和 UT，未执行编译、部署、功能测试、AB 或 CD。