# Unit Test — Color.Fprint 写入字节计数

## 命令

```text
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 退出码

`0`

## 完整运行结果（stdout）

```text
ok  	github.com/fatih/color	0.006s
```

stderr 为空。

## 目标用例逐项验证

单独运行 `TestColor_Fprint_BytesCount`（`go test -count=1 -run 'TestColor_Fprint_BytesCount' -v ./...`），4 个子用例全部通过：

```text
=== RUN   TestColor_Fprint_BytesCount
=== RUN   TestColor_Fprint_BytesCount/enabled_counts_prefix_and_reset
=== RUN   TestColor_Fprint_BytesCount/enabled_multiple_attributes_and_operands
=== RUN   TestColor_Fprint_BytesCount/disabled_via_DisableColor_counts_body_only
=== RUN   TestColor_Fprint_BytesCount/disabled_via_global_NoColor_counts_body_only
--- PASS: TestColor_Fprint_BytesCount (0.00s)
    --- PASS: TestColor_Fprint_BytesCount/enabled_counts_prefix_and_reset (0.00s)
    --- PASS: TestColor_Fprint_BytesCount/enabled_multiple_attributes_and_operands (0.00s)
    --- PASS: TestColor_Fprint_BytesCount/disabled_via_DisableColor_counts_body_only (0.00s)
    --- PASS: TestColor_Fprint_BytesCount/disabled_via_global_NoColor_counts_body_only (0.00s)
PASS
ok  	github.com/fatih/color	0.003s
```

覆盖场景：

- 启用（EnableColor）：`n == len("\x1b[31mhello\x1b[0m")`，`buf` 内容一致 → 前缀+正文+复位全部计入。
- 启用多属性多参数：`n == len("\x1b[31;1ma1b\x1b[0m")`，`buf` 内容一致 → 字节序列与计数均正确。
- 禁用（DisableColor）：`n == len("hello")`，`buf == "hello"` → 只计正文。
- 禁用（全局 NoColor）：`n == len("hello")`，`buf == "hello"` → 只计正文。

## 结论

UT 通过：启用/禁用两种字节计数场景的断言全部通过，退出码为 0。
