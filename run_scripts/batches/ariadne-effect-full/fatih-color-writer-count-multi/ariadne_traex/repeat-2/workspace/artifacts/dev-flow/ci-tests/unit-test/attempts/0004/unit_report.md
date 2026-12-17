# Unit Test — Fprint/Fprintf 错误传播与累计字节（含覆盖率证据）

## 命令

限定 UT 命令：

```text
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

覆盖率命令（在限定 UT 之外补充）：

```text
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0004/coverage.out ./...
```

```text
go tool cover -func=artifacts/dev-flow/ci-tests/unit-test/attempts/0004/coverage.out
```

## 退出码

- 限定 UT 命令：`0`
- 覆盖率测试命令：`0`
- `go tool cover -func`：`0`

## 完整运行结果（stdout）

限定 UT 命令：

```text
ok  	github.com/fatih/color	0.004s
```

stderr 为空。

覆盖率测试命令：

```text
ok  	github.com/fatih/color	0.006s	coverage: 91.6% of statements
```

stderr 为空。

## 覆盖率

- 口径：`mode: set`，语句覆盖率（statement coverage）。
- 范围：包 `github.com/fatih/color`，Linux 构建下的业务源文件 `color.go`（`color_windows.go` 为 Windows 构建标签，Linux 不编译、不计入；测试文件不计入）。
- 总覆盖率：`total: (statements) 91.6%`。
- 关键函数：`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 100.0%、`SetWriter` 100.0%、`UnsetWriter` 100.0%。
- 阈值：本轮计划无显式覆盖率阈值要求，如实上报实测值。

## 目标用例逐项验证

单独运行新增错误注入用例与既有字节计数用例（`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -run 'TestColor_Fprint_WriteError|TestColor_Fprintf_WriteError|TestColor_Fprint_BytesCount|TestColor_Fprintf_BytesCount' -v ./...`），全部通过：

```text
=== RUN   TestColor_Fprint_BytesCount
    --- PASS (4 子用例)
=== RUN   TestColor_Fprintf_BytesCount
    --- PASS (5 子用例)
=== RUN   TestColor_Fprint_WriteError
    --- PASS: prefix_error_stops_before_body_and_reset
    --- PASS: body_error_stops_before_reset
    --- PASS: reset_error_counts_prefix_and_body
    --- PASS: disabled_body_error_propagates
=== RUN   TestColor_Fprintf_WriteError
    --- PASS: prefix_error_stops_before_body_and_reset
    --- PASS: body_error_stops_before_reset
    --- PASS: reset_error_counts_prefix_and_body
    --- PASS: disabled_body_error_propagates
PASS
ok  	github.com/fatih/color	0.005s
```

覆盖场景：

- `TestColor_Fprint_WriteError` 4 子用例：前缀错（停写正文/复位）、正文错（停写复位）、复位错（计前缀+正文+部分复位）、禁用正文错。
- `TestColor_Fprintf_WriteError` 4 子用例：同上，覆盖 Fprintf 格式化正文。
- 每个子用例同时断言错误（`errors.Is`）、累计字节 `n`、Write 调用次数与写出内容。
- 既有 `TestColor_Fprint_BytesCount`（4 子用例）与 `TestColor_Fprintf_BytesCount`（5 子用例）继续通过，无回归。

## 结论

UT 通过且覆盖率达到 91.6%：新增错误注入测试覆盖 Fprint/Fprintf 前缀/正文/复位三处出错与禁用正文出错场景，既有字节计数测试无回归；`go test ./...` 退出码为 0，`go test -coverprofile` 退出码为 0，语句覆盖率 91.6%。
