# unit_test 报告（本地 UT，attempt 0009 —— 第二次 go test，构建后复验）

- 阶段：unit_test（REQ-9 完整 CI 的第二次本地 UT：`go build ./...` 成功后对同一候选再次运行指定 go test，确认退出码为 0 且新增回归仍被实际发现并运行）
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0（PASS）**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本：`artifacts/dev-flow/ci-tests/unit-test/attempts/0009/command.txt`
- 退出码：`artifacts/dev-flow/ci-tests/unit-test/attempts/0009/exit-code.txt`（`0`）
- 全量（非 verbose）输出：`artifacts/dev-flow/ci-tests/unit-test/attempts/0009/test-output.txt`
- 全量 verbose 输出（用于核对回归被实际运行）：`artifacts/dev-flow/ci-tests/unit-test/attempts/0009/test-run.txt`

## 结果（通过）

```text
ok  	github.com/fatih/color	0.007s
```

全量 `-v` 运行共 **54 个 `=== RUN` / 54 个 `--- PASS`**，无 `SKIP`、无 `FAIL`、无 `panic`；`PASS` 结尾，退出码 0。新增回归（`TestColor_Fprint_ByteCount`、`TestColor_Fprintf_ByteCount`、`TestColor_Fprint_ErrorPropagation`、`TestColor_Fprintf_ErrorPropagation`、`TestColor_Fprint_WriteOrderErrorPropagation`、`TestColor_Fprintf_WriteOrderErrorPropagation` 及其子测试）与既有用例均被实际发现并运行且通过。

## 结论

unit_test **通过**，退出码 0。`go build ./...` 后的第二次 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 仍全部通过；命令、退出码与结果均已保存。覆盖率以 attempt 0008 实测的 statement 90.8% 为准（同一候选未改动）。
