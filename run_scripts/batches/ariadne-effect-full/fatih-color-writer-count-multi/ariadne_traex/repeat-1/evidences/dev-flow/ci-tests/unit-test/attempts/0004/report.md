# 单元测试报告（attempts/0004）

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`
- source 快照：`4604138ead807a0494489d4378109949c4c58490d91add2392b2f9ca33ff2ef3`
- test 快照：`bccde8b6ad288306e0db5e0d20d50a9b6339b2c76309e380edc403897832bdad`
- 快照生成时间：2026-12-05T08:55:41Z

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

- `TestColor_Fprint_ByteCount/enabled`、`/disabled` — 启用/关闭颜色两种状态，`n == buf.Len()` 且内容正确。
- `TestColor_Fprintf_ByteCount/enabled`、`/disabled`、`/utf8_by_bytes_not_runes` — 复杂格式 + UTF-8 按字节计、禁用颜色纯正文。

首错即停（错误传播），每组 9 个子用例，覆盖前缀/正文/复位三阶段 × {error, short_write, partial_write_with_error}：

- `TestColor_Fprint_StopsOnWriteError`：`prefix_error`/`body_error`/`reset_error`、`prefix_short_write`/`body_short_write`/`reset_short_write`、`prefix_partial_write_with_error`/`body_partial_write_with_error`/`reset_partial_write_with_error` — 全部 PASS。
- `TestColor_Fprintf_StopsOnWriteError`：同样 9 个子用例 — 全部 PASS。

本轮新增的 `partial_write_with_error` 用例验证故障 Writer 在第 1/2/3 次 Write 同时返回部分字节与 sentinel 错误时，`Fprint`/`Fprintf` 返回截至该次写入的累计成功字节数 `n` 与该首个错误，且不再写后续片段（`w.calls == failOn`）。

全部测试通过，`exit_code = 0`。

证据：`command.txt`（命令+退出码）、`stdout.txt`、`verbose.txt`、`coverage.txt`。
