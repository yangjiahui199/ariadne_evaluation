# unit_test 报告（本地 UT，attempt 0005，文档说明轮 REQ-10）

- 阶段：unit_test
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0（PASS）**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0005/command.txt`
- 退出码保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0005/exit-code.txt`（`0`）
- 全量输出保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0005/test-output.txt`

## 结果（通过）

```text
ok  	github.com/fatih/color	0.007s
```

针对既有回归用例的定向运行（`go test -count=1 -run 'TestFprintByteCount|TestFprintfByteCount|TestFprintWriteError|TestFprintfWriteError' -v ./...`，原始输出见 `test-regression.txt`）全部 PASS，关键结果：

- `TestFprintByteCount`（5 个子用例）：启用单/多属性（n 计入 ANSI 前缀 + 正文 + 复位）、禁用全局 NoColor / NO_COLOR env / DisableColor（n 仅正文）。
- `TestFprintfByteCount`（8 个子用例）：启用简单/多参数/宽度精度/UTF-8（按字节非 rune）、禁用三种形式 + UTF-8。
- `TestFprintWriteError`（4 个子用例）：前缀部分写入失败（calls=1）、正文部分写入失败（calls=2）、复位部分写入失败（calls=3）、前缀 0 字节失败（calls=1）。
- `TestFprintfWriteError`（3 个子用例）：前缀/正文/复位部分写入失败（calls=1/2/3）。

全部通过，无 `SKIP`、无 `FAIL`；既有的包内其余测试继续通过。

## 本轮文档改动对行为的影响核验（通过）

本轮（REQ-10）仅修改 color.go 中 Fprint/Fprintf 导出函数 GoDoc 注释，未改任何可执行语句，因此既有 Fprint/Fprintf 字节计数与错误处理用例全部保持通过，验证文档说明未破坏既有行为。

## 回归覆盖核验（AC-15/16/17）

- 两个打印入口：`Fprint`（TestFprintByteCount / TestFprintWriteError）、`Fprintf`（TestFprintfByteCount / TestFprintfWriteError）各有对应用例，为标准 `TestXxx`、无 build tag、无 `t.Skip/t.Skipf/t.SkipNow`。
- 颜色启用：显式 `NoColor=false` + `NO_COLOR=""`，断言含 ANSI 彩色前缀（`\x1b[31m` 等）与复位（`\x1b[0m`）的完整输出与字节数；颜色关闭：全局 `NoColor` / `NO_COLOR` 非空 / `DisableColor()` 三种形式，断言仅正文、无 ANSI。
- 三阶段写入错误：`failWriter` 记录 `Write` 调用次数，按 `limit` 在第 1/2/3 次 `Write` 返回部分字节并携带 sentinel 错误（`errors.New("boom")`），分别对应前缀/正文/复位；断言返回 error==sentinel、n==累计写出字节（含该次局部写入）、`calls` 等于首错处停止、缓冲内容精确匹配。
- 断言为精确相等校验（n / err / Write 调用次数 / 缓冲内容），未删减、未弱化。
- 仅使用 `bytes.Buffer` 与内存 `failWriter`，无网络/文件系统/外部进程等真实外部服务（`os.Stderr` 仅出现于既有 `TestColorVisual`，非本轮新增回归，未改动）。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.005s	coverage: 87.1% of statements
```

- statement coverage：**87.1%**（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法覆盖：`Fprintf` 100.0%、`Fprint` 100.0%、`countingWriter.Write` 100.0%。
- 计划 `coverage_threshold=null`，无阈值要求，此覆盖率为真实实测，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。
