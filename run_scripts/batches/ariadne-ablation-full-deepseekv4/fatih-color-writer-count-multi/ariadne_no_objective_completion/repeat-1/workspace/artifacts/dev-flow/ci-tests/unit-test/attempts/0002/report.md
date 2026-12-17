# unit_test 报告（本地 UT）

- 阶段：unit_test（attempt 0002，修复 `Color.Fprint`/`Color.Fprintf` 成功字节数后的重验）
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0002/command.txt`
- 退出码保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0002/exit-code.txt`（`go_test_exit=0`）

## 结果

- 退出码：`0`
- 全量测试输出：

```text
ok  	github.com/fatih/color	0.004s
```

## 成功字节数用例（Fprint / Fprintf）

`go test -count=1 -v -run 'TestColor_Fprint_Bytes|TestColor_Fprintf_Bytes'`（原始输出见 `test-bytecount.txt`）：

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
PASS
```

### Fprint

- 启用颜色：`single_attribute`（`New(FgRed)`，`n==len("\x1b[31mhello\x1b[0m")==14`）、
  `multiple_attributes`（`New(FgRed,Bold)`，前缀 `"\x1b[31;1m"`）、`non-string_operands`（`1,2`）
  均通过，断言 `n == len(want)` 且 `n == buf.Len()`，输出内容为前缀 + 正文 + 复位 `"\x1b[0m"`。
- 禁用颜色：`local DisableColor` 与 `global NoColor` 均通过，断言 `n == len("hello")` 且无 ANSI 序列。

### Fprintf

- 启用颜色：`simple_format`（`"hello %s"`→`"hello world"`）、`complex_format`（`"%-8s=%04d"`，
  正文与 `fmt.Sprintf` 一致）、`utf-8_multibyte`（`"héllo"` 6 字节/5 字符，按字节计）
  均通过，断言 `n == len(want)` 且 `n == buf.Len()`，格式化内容不变。
- 禁用颜色：`local DisableColor`（`"hi %d"`→`"hi 1"`，`n==4`）与 `global NoColor`（`"%s"`→`"héllo"`，
  `n==6` 按字节计）均通过，无 ANSI 序列。

全部对应验收点 `acc-fprint-*` 与 `acc-fprintf-*` 覆盖，且包内其余既有测试全部通过。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.011s	coverage: 89.7% of statements
```

- statement coverage：89.7%（原始输出见 `coverage.txt`）。

## 结论

unit_test **通过**，退出码 0。上一轮失败用例 `TestColor_Fprint_Bytes_Enabled` 的复位序列漏计问题已修复；
本轮 `Fprint` 与 `Fprintf` 的启用/禁用颜色各用例全部通过。
