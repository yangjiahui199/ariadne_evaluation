# Unit Test — Fprint/Fprintf 第一个写入错误传播与累计字节

## 命令

```text
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 退出码

`0`

## 完整运行结果（stdout）

```text
ok  	github.com/fatih/color	0.004s
```

stderr 为空。

## 目标用例逐项验证

单独运行新增错误注入用例与既有字节计数用例（`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -run 'TestColor_Fprint_WriteError|TestColor_Fprintf_WriteError|TestColor_Fprint_BytesCount|TestColor_Fprintf_BytesCount' -v ./...`），全部通过：

```text
=== RUN   TestColor_Fprint_BytesCount
    ... (4 子用例 PASS)
=== RUN   TestColor_Fprintf_BytesCount
    ... (5 子用例 PASS)
=== RUN   TestColor_Fprint_WriteError
--- PASS: TestColor_Fprint_WriteError/prefix_error_stops_before_body_and_reset
--- PASS: TestColor_Fprint_WriteError/body_error_stops_before_reset
--- PASS: TestColor_Fprint_WriteError/reset_error_counts_prefix_and_body
--- PASS: TestColor_Fprint_WriteError/disabled_body_error_propagates
=== RUN   TestColor_Fprintf_WriteError
--- PASS: TestColor_Fprintf_WriteError/prefix_error_stops_before_body_and_reset
--- PASS: TestColor_Fprintf_WriteError/body_error_stops_before_reset
--- PASS: TestColor_Fprintf_WriteError/reset_error_counts_prefix_and_body
--- PASS: TestColor_Fprintf_WriteError/disabled_body_error_propagates
PASS
ok  	github.com/fatih/color	0.006s
```

覆盖场景：

- `TestColor_Fprint_WriteError` 4 子用例：前缀错（停写正文/复位）、正文错（停写复位）、复位错（计前缀+正文+部分复位）、禁用正文错。
- `TestColor_Fprintf_WriteError` 4 子用例：同上，覆盖 Fprintf 格式化正文。
- 每个子用例同时断言错误（`errors.Is`）、累计字节 `n`、Write 调用次数与写出内容。
- 既有 `TestColor_Fprint_BytesCount`（4 子用例）与 `TestColor_Fprintf_BytesCount`（5 子用例）继续通过，无回归。

## 结论

UT 通过：新增错误注入测试覆盖 Fprint/Fprintf 前缀/正文/复位三处出错与禁用正文出错场景，既有字节计数测试无回归；`go test ./...` 退出码为 0。
