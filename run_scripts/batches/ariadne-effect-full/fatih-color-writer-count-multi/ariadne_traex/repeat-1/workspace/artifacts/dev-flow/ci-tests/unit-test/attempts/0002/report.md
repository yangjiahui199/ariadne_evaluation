# 单元测试报告（attempts/0002）

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`
- source 快照：`8e0b1978ff188ed5ea315503f684687b2ee03bb76ee990d113c4873b64f1ec71`
- test 快照：`d3cb8046e0664371d72e3b8195de957758a600e2cb92a8c1eeaa5140f4513f03`
- 快照生成时间：2026-12-05T07:48:44Z

## 命令

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 结果

- 退出码：`0`
- 标准输出：`ok  github.com/fatih/color`
- 覆盖率：`85.6% of statements`（计划 `coverage_requirement: null`，无显式阈值，如实报告）

## 关键用例（verbose）

- `TestColor_Fprint_ByteCount/enabled` — PASS：`New(FgRed).EnableColor()` 写 `"hello"`，`n == len("\x1b[31mhello\x1b[0m") == buf.Len()`，内容含 ANSI 前缀+复位。
- `TestColor_Fprint_ByteCount/disabled` — PASS：`New(FgRed).DisableColor()` 写 `"hello"`，`n == 5 == buf.Len()`，内容为纯正文、无 `\x1b`。
- `TestColor_Fprintf_ByteCount/enabled` — PASS：复杂格式 `"你好 %s=%d %q %x"` + UTF-8 参数，`n == len(前缀+格式化正文+复位) == buf.Len()`，格式化内容完整保留。
- `TestColor_Fprintf_ByteCount/disabled` — PASS：`DisableColor()` 后 `n == len(格式化正文) == buf.Len()`，内容为纯正文、无 `\x1b`。
- `TestColor_Fprintf_ByteCount/utf8_by_bytes_not_runes` — PASS：`"你好"`（2 个 rune、6 字节），禁用颜色 `n == 6`（字节）而非 2（rune 数），UTF-8 正文完整保留。

全部测试通过，`exit_code = 0`。

证据：`command.txt`（命令+退出码）、`stdout.txt`、`verbose.txt`、`coverage.txt`。
