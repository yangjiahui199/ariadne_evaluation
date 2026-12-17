# unit_test 报告（本地 UT，attempt 0008 —— 第一次 go test）

- 阶段：unit_test（REQ-9 完整 CI 的第一次本地 UT：对当前候选全量运行指定 go test，确认退出码为 0 且新增回归确被实际发现并运行）
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0（PASS）**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本：`artifacts/dev-flow/ci-tests/unit-test/attempts/0008/command.txt`
- 退出码：`artifacts/dev-flow/ci-tests/unit-test/attempts/0008/exit-code.txt`（`0`）
- 全量（非 verbose）输出：`artifacts/dev-flow/ci-tests/unit-test/attempts/0008/test-output.txt`
- 全量 verbose 输出（用于核对回归被实际运行）：`artifacts/dev-flow/ci-tests/unit-test/attempts/0008/test-run.txt`

## 结果（通过）

```text
ok  	github.com/fatih/color	0.005s
```

全量 `-v` 运行共 **54 个 `=== RUN` / 54 个 `--- PASS`**，无 `SKIP`、无 `FAIL`、无 `panic`；`PASS` 结尾，退出码 0。

## 新增回归确被该命令实际发现并运行（AC-16 / AC-17 / AC-19 复核）

verbose 输出中确认以下无 build tag、无 t.Skip 的真实 `TestXxx`（含子测试）全部被 `go test ./...` 发现并运行且 PASS：

- `TestColor_Fprint_ByteCount`：`enabled_single_attribute`、`enabled_multiple_attributes`、`disabled_NO_COLOR_env`、`disabled_global_NoColor`、`disabled_DisableColor`（覆盖 AC-1~AC-4）。
- `TestColor_Fprintf_ByteCount`：`enabled_format_verbs`、`enabled_utf-8_multibyte`、`disabled_NO_COLOR_env`、`disabled_global_NoColor`、`disabled_DisableColor`（覆盖 AC-7~AC-9）。
- `TestColor_Fprint_ErrorPropagation` / `TestColor_Fprintf_ErrorPropagation`：`prefix_error`、`body_error`、`reset_error`（failingWriter 按累计字节阈值，覆盖前缀/正文/复位三片段）。
- `TestColor_Fprint_WriteOrderErrorPropagation` / `TestColor_Fprintf_WriteOrderErrorPropagation`：`prefix_error`、`body_error`、`reset_error`、`body_error_disabled_NO_COLOR`、`body_error_disabled_global_NoColor`、`body_error_disabled_DisableColor`（failOnWriteWriter 按第 1/2/3 次 Write，覆盖两入口 × 启用三片段 × 三禁用方式，AC-10~AC-15、AC-19）。

既有用例（`TestColor`、`TestNoColor`、`TestNoColor_Env`、`TestRGB`、`TestIssue206_*`、`TestIssue218`、`TestColor_Fprintln_Newline` 等）全部保留并通过，未加 `t.Skip`、未放松或删除断言、未使用真实外部服务（仅进程内 bytes.Buffer 与内存故障 Writer）。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.005s	coverage: 90.8% of statements
```

- statement coverage：**90.8%**（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法：`Fprint` 100.0%、`Fprintf` 100.0%、`SetWriter` 100.0%、`UnsetWriter` 100.0%、`countingWriter.Write` 85.7%。`Write` 的 85.7% 对应“错误后拒绝后续写入”分支（`return 0, cw.err`）未直接命中——该分支为内部兜底，主路径由 `Fprint`/`Fprintf` 的显式提前返回保证，符合实现语义。
- 计划 `coverage_threshold=null`，无阈值要求；此覆盖率为真实实测，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。指定命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 已实际发现并运行全部新增回归（字节计数 + 错误传播 + 写入次序错误传播）且全部通过；命令、退出码与结果均已保存。
