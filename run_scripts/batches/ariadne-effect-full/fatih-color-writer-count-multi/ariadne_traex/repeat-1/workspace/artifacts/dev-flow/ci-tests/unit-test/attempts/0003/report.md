# 单元测试报告（attempts/0003）

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`
- source 快照：`4604138ead807a0494489d4378109949c4c58490d91add2392b2f9ca33ff2ef3`
- test 快照：`ecfa997e88bd21c48b0235434a939ecea4b135db51f0758e40aa0af28ab38b8d`
- 快照生成时间：2026-12-05T08:20:53Z

## 命令

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 结果

- 退出码：`0`
- 标准输出：`ok  github.com/fatih/color`
- 覆盖率：`88.3% of statements`（计划 `coverage_requirement: null`，无显式阈值，如实报告）

## 关键用例（verbose，全部 PASS）

字节计数（无错误场景）：

- `TestColor_Fprint_ByteCount/enabled` — `New(FgRed).EnableColor()` 写 `"hello"`，`n == len("\x1b[31mhello\x1b[0m") == buf.Len()`。
- `TestColor_Fprint_ByteCount/disabled` — `DisableColor()` 后 `n == 5 == buf.Len()`，纯正文、无 `\x1b`。
- `TestColor_Fprintf_ByteCount/enabled` — 复杂格式 `"你好 %s=%d %q %x"` + UTF-8 参数，`n == len(前缀+格式化正文+复位) == buf.Len()`。
- `TestColor_Fprintf_ByteCount/disabled` — `DisableColor()` 后 `n == len(格式化正文) == buf.Len()`。
- `TestColor_Fprintf_ByteCount/utf8_by_bytes_not_runes` — `"你好"`（2 rune、6 字节），禁用颜色 `n == 6`（字节）而非 2。

首错即停（错误传播）：

- `TestColor_Fprint_StopsOnWriteError` 的 `prefix_error`/`body_error`/`reset_error`/`prefix_short_write`/`body_short_write`/`reset_short_write` — 全部 PASS：任一失败片段之后不再写后续片段，返回累计 n 与首个错误（或 `io.ErrShortWrite`）。
- `TestColor_Fprintf_StopsOnWriteError` 的六个子用例 — 全部 PASS，语义同 Fprint。

全部测试通过，`exit_code = 0`。

证据：`command.txt`（命令+退出码）、`stdout.txt`、`verbose.txt`、`coverage.txt`。
