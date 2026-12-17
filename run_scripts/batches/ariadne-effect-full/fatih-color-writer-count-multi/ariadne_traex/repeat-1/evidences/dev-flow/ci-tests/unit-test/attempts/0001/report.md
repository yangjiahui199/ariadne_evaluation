# unit_test 报告（attempts/0001）

- 计划：`fprint-bytecount`
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 环境：`NO_COLOR` 清除（`env -u NO_COLOR`）、`TERM=xterm`、`CLICOLOR_FORCE=1`
- 退出码：`0`
- 输出：`ok  	github.com/fatih/color	0.003s`
- 覆盖率：`84.1% of statements`（无显式阈值要求，如实报告）

## 关键用例验证

`go test -run TestColor_Fprint_ByteCount -v` 结果：

```
=== RUN   TestColor_Fprint_ByteCount
=== RUN   TestColor_Fprint_ByteCount/enabled
=== RUN   TestColor_Fprint_ByteCount/disabled
--- PASS: TestColor_Fprint_ByteCount (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/enabled (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/disabled (0.00s)
PASS
ok  	github.com/fatih/color	0.004s
```

- **enabled**（acc-enabled）：`New(FgRed).EnableColor()` 写 `"hello"` → `n == len("\x1b[31mhello\x1b[0m") == 14`，且 `buf` 内容等于该彩色字节（含 ANSI 前缀 `\x1b[31m` + 正文 + 复位 `\x1b[0m`），并断言 `n == buf.Len()`。
- **disabled**（acc-disabled）：`New(FgRed).DisableColor()` 写 `"hello"` → `n == 5`，`buf` 内容为纯正文 `"hello"`、无 `\x1b`，并断言 `n == buf.Len()`。

## 结论

**unit_test 结论：passed（退出码 0）。**
