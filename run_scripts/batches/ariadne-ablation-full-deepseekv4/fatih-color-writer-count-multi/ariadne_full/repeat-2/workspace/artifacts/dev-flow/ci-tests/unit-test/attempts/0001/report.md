# unit_test 报告（本地 UT，attempt 0001）

- 阶段：unit_test
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0（PASS）**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/command.txt`
- 退出码保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/exit-code.txt`（`0`）
- 全量输出保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/test-output.txt`

## 结果（通过）

```text
ok  	github.com/fatih/color	0.004s
```

针对字节计数用例的定向运行（`go test -v -run 'TestFprintByteCount'`，原始输出见 `test-bytecount.txt`）：

```text
--- PASS: TestFprintByteCount (0.00s)
    --- PASS: TestFprintByteCount/enabled_single_attribute_counts_prefix_and_reset (0.00s)
    --- PASS: TestFprintByteCount/enabled_multiple_attributes_counts_prefix_and_reset (0.00s)
    --- PASS: TestFprintByteCount/disabled_global_NoColor_counts_body_only (0.00s)
    --- PASS: TestFprintByteCount/disabled_NO_COLOR_env_counts_body_only (0.00s)
    --- PASS: TestFprintByteCount/disabled_DisableColor_counts_body_only (0.00s)
```

覆盖 AC-1（单属性 `n==11`）、AC-2（多属性 `n==13`）、AC-3（NO_COLOR / 全局 NoColor `n==2`）、AC-4（DisableColor `n==2`），并断言返回 `n` 与底层 `bytes.Buffer` 接收字节数一致、缓冲区内容精确匹配。包内其余既有测试全部通过，无 `SKIP`、无 `FAIL`。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.005s	coverage: 88.8% of statements
```

- statement coverage：**88.8%**（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法覆盖：`Fprint` 100.0%、`countingWriter.Write`（color.go:256）100.0%、`SetWriter`/`UnsetWriter` 100.0%。
- 计划 `coverage_threshold=null`，无阈值要求，此覆盖率为真实实测，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。
