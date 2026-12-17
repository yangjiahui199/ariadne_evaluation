# Unit Test — Color.Fprintf 写入字节计数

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

单独运行 `TestColor_Fprintf_BytesCount`（`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -run 'TestColor_Fprintf_BytesCount' -v ./...`），5 个子用例全部通过：

```text
=== RUN   TestColor_Fprintf_BytesCount
=== RUN   TestColor_Fprintf_BytesCount/enabled_counts_prefix_and_reset
=== RUN   TestColor_Fprintf_BytesCount/enabled_complex_format_with_width_and_precision
=== RUN   TestColor_Fprintf_BytesCount/enabled_utf8_multibyte_counts_bytes_not_runes
=== RUN   TestColor_Fprintf_BytesCount/disabled_via_DisableColor_counts_body_only
=== RUN   TestColor_Fprintf_BytesCount/disabled_via_global_NoColor_counts_body_only
--- PASS: TestColor_Fprintf_BytesCount (0.00s)
    --- PASS: TestColor_Fprintf_BytesCount/enabled_counts_prefix_and_reset (0.00s)
    --- PASS: TestColor_Fprintf_BytesCount/enabled_complex_format_with_width_and_precision (0.00s)
    --- PASS: TestColor_Fprintf_BytesCount/enabled_utf8_multibyte_counts_bytes_not_runes (0.00s)
    --- PASS: TestColor_Fprintf_BytesCount/disabled_via_DisableColor_counts_body_only (0.00s)
    --- PASS: TestColor_Fprintf_BytesCount/disabled_via_global_NoColor_counts_body_only (0.00s)
PASS
ok  	github.com/fatih/color	0.004s
```

覆盖场景：

- 启用（EnableColor，单属性）：`n == len(前缀+正文+复位)`，`buf` 内容一致 → 前缀+正文+复位全部按字节计入。
- 启用多属性复杂格式（`%05.2f %d %s`）：`n == len(want)`，`buf == want` → 宽度/精度格式化后的字节序列与计数均正确。
- 启用 UTF-8 多字节（`"héllo 世界"`）：`n == len(want)`（字节数，非符文数），`buf == want`，`checkRunes` 守卫确认字节数 != 符文数。
- 禁用（DisableColor）：`n == len(正文)`，`buf == 正文` → 只计正文。
- 禁用（全局 NoColor）：`n == len(正文)`，`buf == 正文` → 只计正文。

## 结论

UT 通过：启用/禁用、复杂格式与 UTF-8 字节计数及内容一致性断言全部通过，退出码为 0。
