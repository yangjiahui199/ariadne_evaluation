# unit_test 报告（本地 UT，attempt 0002）

- 阶段：unit_test（修正测试期望后重验）
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0（PASS）**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0002/command.txt`
- 退出码保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0002/exit-code.txt`（`0`）
- 全量输出保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0002/test-output.txt`

## 结果（通过）

```text
ok  	github.com/fatih/color	0.005s
```

针对字节计数用例的定向运行（`go test -v -run 'TestColor_Fprint_ByteCount'`，原始输出见 `test-bytecount.txt`）：

```text
--- PASS: TestColor_Fprint_ByteCount (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/enabled_single_attribute (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/enabled_multiple_attributes (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/disabled_NO_COLOR_env (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/disabled_global_NoColor (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/disabled_DisableColor (0.00s)
```

覆盖 AC-1（单属性 n==11）、AC-2（多属性 n==13）、AC-3（NO_COLOR / 全局 NoColor n==2）、AC-4（DisableColor n==2），并断言缓冲区内容与返回 n 一致。包内其余既有测试全部通过，无 `SKIP`、无 `FAIL`。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.005s	coverage: 88.8% of statements
```

- statement coverage：**88.8%**（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法覆盖：`Fprint` 100.0%、`countingWriter.Write`（经 Fprint 路径）100.0%、`SetWriter`/`UnsetWriter` 100.0%。
- 计划 `coverage_threshold=null`，无阈值要求，此覆盖率为真实实测，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。测试期望顺序笔误已在 attempt 0001 后自愈修正（`color_test.go` 的 `wantOutput`），本轮全量测试通过。
