# unit_test 报告（本地 UT，attempt 0006）

- 阶段：unit_test（对 Color.Fprint / Color.Fprintf 累计交付的完整复核重验）
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0006/command.txt`
- 退出码保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0006/exit-code.txt`（`go_test_exit=0`）

## 结果

- 退出码：`0`
- 全量测试输出：

```text
ok  	github.com/fatih/color	0.005s
```

全量 `-v` 列出所有测试，无 `--- SKIP`、无 `FAIL`，既有用例与新增用例全部执行并通过（原始输出见 `test-output.txt`）。

## 字节计数与错误即停用例（Fprint / Fprintf）

`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -v -run 'TestColor_Fprint_Bytes|TestColor_Fprintf_Bytes|TestColor_Fprint_ErrorStop|TestColor_Fprintf_ErrorStop|TestColor_Fprint_NoColor_ErrorStop|TestColor_Fprintf_NoColor_ErrorStop' ./`（原始输出见 `test-bytecount.txt`）全部通过：

- `TestColor_Fprint_Bytes_Enabled`：`single_attribute`、`multiple_attributes`、`non-string_operands`。
- `TestColor_Fprint_Bytes_Disabled`：`local_DisableColor`、`global_NoColor`。
- `TestColor_Fprintf_Bytes_Enabled`：`simple_format`、`complex_format`、`utf-8_multibyte`。
- `TestColor_Fprintf_Bytes_Disabled`：`local_DisableColor`、`global_NoColor`。
- `TestColor_Fprint_ErrorStop`：`prefix_error`、`body_error`、`reset_error`、`partial_prefix_write`。
- `TestColor_Fprintf_ErrorStop`：`prefix_error`、`body_error`、`reset_error`、`partial_prefix_write`。
- `TestColor_Fprint_NoColor_ErrorStop`：`local_DisableColor`、`global_NoColor`。
- `TestColor_Fprintf_NoColor_ErrorStop`：`local_DisableColor`、`global_NoColor`。

覆盖两个打印入口（Fprint/Fprintf）、启用/关闭颜色两种状态，以及前缀/正文/复位各写入阶段的错误即停与传播；断言 `n == len(want)`、`n == buf.Len()`、输出内容比对、`err == errSentinel`、累计 n 含失败那次局部 n、后续片段未写（Write 调用次数）。包内其余既有测试全部通过。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.005s	coverage: 87.1% of statements
```

- statement coverage：87.1%（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法覆盖：`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 100.0%。
  `SetWriter`/`UnsetWriter` 现为 0.0%（`Fprint`/`Fprintf` 已不再调用，但仍保留为公开低阶方法），
  覆盖率为真实实测，无阈值要求，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。本轮未修改任何源码或测试文件，全量测试仍通过。
