# unit_test — 错误传播实现（Fprint/Fprintf）UT 结果

## 命令（plan.json build_test 规定）

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 退出码

```
0
```

## 结果（原始输出）

```
ok  	github.com/fatih/color	0.004s
```

## 覆盖率（真实测量，plan.json 未规定覆盖率阈值）

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=... ./...
ok  	github.com/fatih/color	0.006s	coverage: 87.1% of statements
total: (statements) 87.1%
```

- `countingWriter.Write`（color.go:255）100.0%，`Color.Fprint`（color.go:277）100.0%，`Color.Fprintf`（color.go:329）100.0%。
- 完整 per-function 报告见 `coverage_func.txt`；原始 profile 见 `coverage.out`。
- 覆盖率口径为 `go test -coverprofile` 真实测量的 statements 覆盖率，仅报告实测值；plan.json 未规定阈值，不伪造“达标”。

## 用例（-run 'TestFprint|TestFprintf' -v，全部 PASS）

- TestFprint_EnabledByteCount、TestFprint_DisabledLocal、TestFprint_DisabledGlobal
- TestFprint_ErrorPrefix / ErrorBody / ErrorReset / ErrorPartialPrefix、TestFprint_DisabledBodyError
- TestFprintf_EnabledByteCount、TestFprintf_ComplexFormatMatchesFmt
- TestFprintf_DisabledLocal、TestFprintf_DisabledGlobal
- TestFprintf_ErrorPrefix / ErrorBody / ErrorReset / ErrorPartialPrefix、TestFprintf_DisabledBodyError

全部通过，退出码 0；未跳过旧用例、未放松断言，仅内存 `bytes.Buffer` 与本地 sentinel 错误。

## 说明

- 本轮 scope 仅 review 与 UT；compile/deploy/functional_test 及 AB/CD 按用户指令不执行（not_run）。
- plan.json 未规定覆盖率阈值；上表为真实测量的 statement 覆盖率，不伪造“达到某阈值”的结论。
