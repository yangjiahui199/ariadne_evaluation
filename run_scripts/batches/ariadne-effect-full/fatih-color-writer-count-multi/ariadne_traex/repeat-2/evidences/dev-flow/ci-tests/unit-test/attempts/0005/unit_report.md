# Unit Test — Color.Fprint/Color.Fprintf 自动化回归测试

## 命令

```text
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 退出码

`0`

## 完整运行结果（stdout）

```text
ok  	github.com/fatih/color	0.005s
```

stderr 为空。

## 目标回归用例逐项验证

单独运行新增/既有相关用例（`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -run 'TestColor_Fprint_BytesCount|TestColor_Fprintf_BytesCount|TestColor_Fprint_WriteError|TestColor_Fprintf_WriteError' -v ./...`），全部通过：

```text
=== RUN   TestColor_Fprint_BytesCount
    --- PASS: enabled_counts_prefix_and_reset
    --- PASS: enabled_multiple_attributes_and_operands
    --- PASS: disabled_via_DisableColor_counts_body_only
    --- PASS: disabled_via_global_NoColor_counts_body_only
=== RUN   TestColor_Fprintf_BytesCount
    --- PASS: enabled_counts_prefix_and_reset
    --- PASS: enabled_complex_format_with_width_and_precision
    --- PASS: enabled_utf8_multibyte_counts_bytes_not_runes
    --- PASS: disabled_via_DisableColor_counts_body_only
    --- PASS: disabled_via_global_NoColor_counts_body_only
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

- `TestColor_Fprint_BytesCount` 4 子用例：启用（单属性/多属性+多操作数）、禁用（`DisableColor()`/全局 `NoColor`），断言返回 `n` 与 Writer 实际字节内容一致。
- `TestColor_Fprintf_BytesCount` 5 子用例：启用、启用复杂格式串 `%05.2f %d %s`、启用 UTF-8 `héllo 世界`（断言字节数≠符文数）、禁用（`DisableColor()`/全局 `NoColor`）。
- `TestColor_Fprint_WriteError` 4 子用例：前缀错（停写正文/复位）、正文错（停写复位）、复位错（计前缀+正文+部分复位）、禁用正文错。
- `TestColor_Fprintf_WriteError` 4 子用例：同上，覆盖 Fprintf 格式化正文。
- 每个错误子用例同时断言第一个错误（`errors.Is`）、累计字节 `n`、Write 调用次数与写出内容。

## 覆盖率（补充证据）

```text
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=.../coverage.out ./...
ok  	github.com/fatih/color	0.006s	coverage: 91.6% of statements
```

- 口径：`mode: set`，语句覆盖率（statement coverage）。
- 范围：包 `github.com/fatih/color`，Linux 构建下的业务源文件 `color.go`（测试文件与 Windows 构建文件不计入）。
- 总覆盖率：`91.6%`；`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 100.0%。
- 阈值：本轮计划无显式覆盖率阈值要求，如实上报实测值。
- 详见 `coverage_report.md`。

## 结论

UT 通过：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0，`ok github.com/fatih/color`；新增错误注入测试覆盖 Fprint/Fprintf 前缀/正文/复位三处出错与禁用正文出错，既有字节计数测试无回归，全部相关回归用例通过；语句覆盖率 91.6%。
