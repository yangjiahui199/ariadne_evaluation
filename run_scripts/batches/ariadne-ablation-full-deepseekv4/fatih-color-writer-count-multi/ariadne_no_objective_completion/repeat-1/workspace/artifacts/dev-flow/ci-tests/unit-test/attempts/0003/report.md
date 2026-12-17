# unit_test 报告（本地 UT）

- 阶段：unit_test（attempt 0003，对「错误即停 + 累计字节」实现变更的完整重验）
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0003/command.txt`
- 退出码保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0003/exit-code.txt`（`go_test_exit=0`）

## 结果

- 退出码：`0`
- 全量测试输出：

```text
ok  	github.com/fatih/color	0.004s
```

## 字节计数与错误即停用例（Fprint / Fprintf）

`go test -count=1 -v -run 'TestColor_Fprint_Bytes|TestColor_Fprintf_Bytes|TestColor_Fprint_ErrorStop|TestColor_Fprintf_ErrorStop|TestColor_Fprint_NoColor_ErrorStop|TestColor_Fprintf_NoColor_ErrorStop'`（原始输出见 `test-bytecount.txt`）：

```text
--- PASS: TestColor_Fprint_Bytes_Enabled (0.00s)
    --- PASS: TestColor_Fprint_Bytes_Enabled/single_attribute (0.00s)
    --- PASS: TestColor_Fprint_Bytes_Enabled/multiple_attributes (0.00s)
    --- PASS: TestColor_Fprint_Bytes_Enabled/non-string_operands (0.00s)
--- PASS: TestColor_Fprint_Bytes_Disabled (0.00s)
    --- PASS: TestColor_Fprint_Bytes_Disabled/local_DisableColor (0.00s)
    --- PASS: TestColor_Fprint_Bytes_Disabled/global_NoColor (0.00s)
--- PASS: TestColor_Fprintf_Bytes_Enabled (0.00s)
    --- PASS: TestColor_Fprintf_Bytes_Enabled/simple_format (0.00s)
    --- PASS: TestColor_Fprintf_Bytes_Enabled/complex_format (0.00s)
    --- PASS: TestColor_Fprintf_Bytes_Enabled/utf-8_multibyte (0.00s)
--- PASS: TestColor_Fprintf_Bytes_Disabled (0.00s)
    --- PASS: TestColor_Fprintf_Bytes_Disabled/local_DisableColor (0.00s)
    --- PASS: TestColor_Fprintf_Bytes_Disabled/global_NoColor (0.00s)
--- PASS: TestColor_Fprint_ErrorStop (0.00s)
    --- PASS: TestColor_Fprint_ErrorStop/prefix_error (0.00s)
    --- PASS: TestColor_Fprint_ErrorStop/body_error (0.00s)
    --- PASS: TestColor_Fprint_ErrorStop/reset_error (0.00s)
    --- PASS: TestColor_Fprint_ErrorStop/partial_prefix_write (0.00s)
--- PASS: TestColor_Fprintf_ErrorStop (0.00s)
    --- PASS: TestColor_Fprintf_ErrorStop/prefix_error (0.00s)
    --- PASS: TestColor_Fprintf_ErrorStop/body_error (0.00s)
    --- PASS: TestColor_Fprintf_ErrorStop/reset_error (0.00s)
    --- PASS: TestColor_Fprintf_ErrorStop/partial_prefix_write (0.00s)
--- PASS: TestColor_Fprint_NoColor_ErrorStop (0.00s)
    --- PASS: TestColor_Fprint_NoColor_ErrorStop/local_DisableColor (0.00s)
    --- PASS: TestColor_Fprint_NoColor_ErrorStop/global_NoColor (0.00s)
--- PASS: TestColor_Fprintf_NoColor_ErrorStop (0.00s)
    --- PASS: TestColor_Fprintf_NoColor_ErrorStop/local_DisableColor (0.00s)
    --- PASS: TestColor_Fprintf_NoColor_ErrorStop/global_NoColor (0.00s)
PASS
```

### Fprint

- 启用颜色成功：`single_attribute`（`New(FgRed)`，`n == len("\x1b[31mhello\x1b[0m") == 14`）、
  `multiple_attributes`（`New(FgRed,Bold)`，前缀 `"\x1b[31;1m"`）、`non-string_operands`（`1,2`）
  均通过，断言 `n == len(want)` 且 `n == buf.Len()`，输出内容为前缀 + 正文 + 复位 `"\x1b[0m"`。
- 禁用颜色成功：`local DisableColor` 与 `global NoColor` 均通过，断言 `n == len("hello")` 且无 ANSI 序列。
- 启用颜色错误即停：`prefix_error`（`n==0`、1 次 Write）、`body_error`（`n==5`、写 `"\x1b[31m"`、2 次 Write）、
  `reset_error`（`n==10`、写 `"\x1b[31mhello"`、3 次 Write）、`partial_prefix_write`（`n==2`、写 `"\x1b["`、1 次 Write）
  均通过，断言 `err == errSentinel`、`n` 含失败那次局部写入字节、后续片段未写。
- 禁用颜色错误即停：局部与全局禁用下正文部分写入 `n==2`、`err == errSentinel`、无前缀/复位。

### Fprintf

- 启用颜色成功：`simple_format`（`"hello %s"`→`"hello world"`，`n==20`）、`complex_format`（`"%-8s=%04d"`，
  正文与 `fmt.Sprintf` 一致）、`utf-8_multibyte`（`"héllo"` 6 字节/5 字符，按字节计）均通过，
  断言 `n == len(want)` 且 `n == buf.Len()`，格式化内容不变。
- 禁用颜色成功：`local DisableColor`（`"hi %d"`→`"hi 1"`，`n==4`）与 `global NoColor`（`"%s"`→`"héllo"`，
  `n==6` 按字节计）均通过，无 ANSI 序列。
- 启用颜色错误即停：与 Fprint 相同的四种注入（前缀/正文/复位失败、前缀部分写入 k=2）均通过。
- 禁用颜色错误即停：局部与全局禁用下正文部分写入 `n==2`、`err == errSentinel`、无前缀/复位。

全部对应验收点 `acc-fprint-*` 与 `acc-fprintf-*`（含错误即停与部分写入），且包内其余既有测试全部通过。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.006s	coverage: 87.1% of statements
```

- statement coverage：87.1%（`go tool cover -func` 原始输出见 `coverage.txt`）。
- 关键方法覆盖：`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 100.0%。
  `SetWriter`/`UnsetWriter` 现为 0.0%（`Fprint`/`Fprintf` 已不再调用，但仍保留为公开低阶方法），
  覆盖率为真实实测，无阈值要求，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。`Fprint` 与 `Fprintf` 的启用/禁用颜色字节计数、首个写入错误即停、
首个错误传播与失败那次局部 n 计入累计字节的各用例全部通过。
