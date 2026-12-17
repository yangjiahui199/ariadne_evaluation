# unit_test 报告（本地 UT + 构建，attempt 0007）

- 阶段：unit_test（完整 CI 的本地验证，含测试与本地构建）
- 测试命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 构建命令：`go build ./...`

## 命令与退出码

按用户要求依次执行：

| 序号 | 命令 | 退出码 | 结果 |
| --- | --- | --- | --- |
| 1 | `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` | 0 | `ok github.com/fatih/color 0.004s` |
| 2 | `go build ./...` | 0 | 无输出（构建成功） |
| 3 | `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` | 0 | `ok github.com/fatih/color 0.005s` |

- 命令文本：`artifacts/dev-flow/ci-tests/unit-test/attempts/0007/command.txt`
- 测试 1 退出码：`artifacts/dev-flow/ci-tests/unit-test/attempts/0007/exit-code.txt`（`go_test_1_exit=0`）
- 构建退出码：`artifacts/dev-flow/ci-tests/unit-test/attempts/0007/build-exit-code.txt`（`go_build_exit=0`）
- 测试 2 退出码：`artifacts/dev-flow/ci-tests/unit-test/attempts/0007/exit-code-2.txt`（`go_test_2_exit=0`）

## 结果

- 全量测试输出（测试 1）：`ok github.com/fatih/color 0.004s`
- 全量测试输出（测试 2）：`ok github.com/fatih/color 0.005s`
- 构建输出为空，退出码 0。
- 全量 `-v` 无 `--- SKIP`、无 `FAIL`，既有用例与新增用例全部执行并通过。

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
ok  	github.com/fatih/color	0.008s	coverage: 87.1% of statements
```

- statement coverage：87.1%（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法覆盖：`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 100.0%。
  `SetWriter`/`UnsetWriter` 现为 0.0%（`Fprint`/`Fprintf` 已不再调用，但仍保留为公开低阶方法），
  覆盖率为真实实测，无阈值要求，不据此判定失败。

## 结论

unit_test **通过**，退出码 0；本地构建 **通过**，退出码 0。本轮未修改任何源码或测试文件，全量测试与构建均通过。
