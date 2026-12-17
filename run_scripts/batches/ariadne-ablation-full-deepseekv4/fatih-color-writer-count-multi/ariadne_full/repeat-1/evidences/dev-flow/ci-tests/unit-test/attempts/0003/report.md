# unit_test 报告（本地 UT，attempt 0003）

- 阶段：unit_test（对 Fprint + Fprintf 字节计数修复的当前代码全量测试）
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

针对字节计数用例的定向运行（`go test -v -run 'TestColor_Fprint_ByteCount|TestColor_Fprintf_ByteCount'`，原始输出见 `test-bytecount.txt`）：

```text
--- PASS: TestColor_Fprint_ByteCount (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/enabled_single_attribute (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/enabled_multiple_attributes (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/disabled_NO_COLOR_env (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/disabled_global_NoColor (0.00s)
    --- PASS: TestColor_Fprint_ByteCount/disabled_DisableColor (0.00s)
--- PASS: TestColor_Fprintf_ByteCount (0.00s)
    --- PASS: TestColor_Fprintf_ByteCount/enabled_format_verbs (0.00s)
    --- PASS: TestColor_Fprintf_ByteCount/enabled_utf-8_multibyte (0.00s)
    --- PASS: TestColor_Fprintf_ByteCount/disabled_NO_COLOR_env (0.00s)
    --- PASS: TestColor_Fprintf_ByteCount/disabled_global_NoColor (0.00s)
    --- PASS: TestColor_Fprintf_ByteCount/disabled_DisableColor (0.00s)
```

覆盖 AC-1（单属性 n==11）、AC-2（多属性 n==13）、AC-3（NO_COLOR/全局 NoColor n==2）、AC-4（DisableColor n==2）、AC-7（格式化动词 n==14，内容完整）、AC-8（UTF-8 `"你好"` n==15，按字节非 rune）、AC-9（禁用 n==5）。包内其余既有测试全部通过，无 `SKIP`、无 `FAIL`。

> 说明：attempt 0002 是在 Fprintf 变更落地前（仅 Fprint 变更）的 UT，其 coverage 显示 `Fprintf` 0.0%。本 attempt 0003 对当前累计变更重跑全量测试，`Fprintf` 已 100.0% 覆盖。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.007s	coverage: 90.8% of statements
```

- statement coverage：**90.8%**（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法覆盖：`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 100.0%、`SetWriter`/`UnsetWriter` 100.0%。
- 计划 `coverage_threshold=null`，无阈值要求，此覆盖率为真实实测，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。Fprint 与 Fprintf 两处字节计数变更均被新用例覆盖并通过全量测试。
