# unit_test 报告（本地 UT，attempt 0003）

- 阶段：unit_test
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0（PASS）**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0003/command.txt`
- 退出码保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0003/exit-code.txt`（`0`）
- 全量输出保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0003/test-output.txt`

## 结果（通过）

```text
ok  	github.com/fatih/color	0.004s
```

针对本轮新增错误处理用例的定向运行（`go test -v -run 'TestFprintWriteError|TestFprintfWriteError'`，原始输出见 `test-error.txt`）：

```text
--- PASS: TestFprintWriteError (0.00s)
    --- PASS: TestFprintWriteError/prefix_fails_after_partial_write (0.00s)
    --- PASS: TestFprintWriteError/body_fails_after_partial_write (0.00s)
    --- PASS: TestFprintWriteError/reset_fails_after_partial_write (0.00s)
    --- PASS: TestFprintWriteError/prefix_fails_with_no_bytes_written (0.00s)
--- PASS: TestFprintfWriteError (0.00s)
    --- PASS: TestFprintfWriteError/prefix_fails_after_partial_write (0.00s)
    --- PASS: TestFprintfWriteError/body_fails_after_partial_write (0.00s)
    --- PASS: TestFprintfWriteError/reset_fails_after_partial_write (0.00s)
PASS
```

覆盖三类错误来源（前缀 / 正文 / 复位，另含前缀 0 字节失败），并断言：返回首个错误、`n` 等于截至该错误（含该次局部写入）的累计字节、出错后不再写入后续片段（通过 `failWriter.calls` 计数验证写入调用次数在首个错误处停止）。既有的字节计数用例（`TestFprintByteCount`/`TestFprintfByteCount`）与包内其余全部测试继续通过，无 `SKIP`、无 `FAIL`。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.012s	coverage: 87.1% of statements
```

- statement coverage：**87.1%**（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法覆盖：`Fprintf` 100.0%、`Fprint` 100.0%、`countingWriter.Write`（color.go:256）100.0%。
- `SetWriter`/`UnsetWriter`（color.go:222/233）覆盖率 0.0%：本轮 `Fprint`/`Fprintf` 改为直接用 `countingWriter` 写入前缀/正文/复位，不再经过这两条低阶路径；两者签名与实现未改动，仍为公开 API。
- 计划 `coverage_threshold=null`，无阈值要求，此覆盖率为真实实测，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。
