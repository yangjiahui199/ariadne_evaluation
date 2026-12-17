# unit_test 报告

- 阶段：unit_test
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**1**
- 时间：2026-12-04T10:17:45Z

## 结果

`FAIL  github.com/fatih/color  0.004s`

### 失败用例

```
--- FAIL: TestColor_Fprint_Bytes_Enabled (0.00s)
    --- FAIL: TestColor_Fprint_Bytes_Enabled/single_attribute (0.00s)
        color_test.go:608: Fprint() n = 10, want 14
        color_test.go:611: Fprint() n = 10, want buf.Len() = 14
    --- FAIL: TestColor_Fprint_Bytes_Enabled/multiple_attributes (0.00s)
        color_test.go:608: Fprint() n = 12, want 16
        color_test.go:611: Fprint() n = 12, want buf.Len() = 16
    --- FAIL: TestColor_Fprint_Bytes_Enabled/non-string_operands (0.00s)
        color_test.go:608: Fprint() n = 8, want 12
        color_test.go:611: Fprint() n = 8, want buf.Len() = 12
```

失败原因：启用颜色时返回的 `n` 少了 4 字节复位序列 `"\x1b[0m"`。
`n = 前缀 + 正文`，而 `buf.Len() = 前缀 + 正文 + 复位`。

### 通过用例

`TestColor_Fprint_Bytes_Disabled`（local DisableColor 与 global NoColor 两个子用例）均通过，
确认禁用颜色路径 `n == 正文长度` 语义正确。包内其余既有测试均通过。

## 结论

**failed**：`req-fprint-total-bytes` 未满足（启用颜色时 n 漏计复位序列）。
