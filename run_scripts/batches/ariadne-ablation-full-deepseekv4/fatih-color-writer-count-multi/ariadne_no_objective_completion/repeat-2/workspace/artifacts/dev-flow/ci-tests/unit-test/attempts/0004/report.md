# unit_test — Fprint/Fprintf 错误传播回归（含前缀/正文/复位部分写入错误注入）UT 结果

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
ok  	github.com/fatih/color	0.005s
```

## 覆盖率（真实测量，plan.json 未规定覆盖率阈值）

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=... ./...
ok  	github.com/fatih/color	0.005s	coverage: 87.1% of statements
total: (statements) 87.1%
```

- `countingWriter.Write`（color.go:255）100.0%，`Color.Fprint`（color.go:277）100.0%，`Color.Fprintf`（color.go:329）100.0%。
- 完整 per-function 报告见 `coverage_func.txt`；原始 profile 见 `coverage.out`。
- 覆盖率口径为 `go test -coverprofile` 真实测量的 statements 覆盖率，仅报告实测值；plan.json 未规定阈值，不伪造“达标”。

## 用例（-run 'TestFprint|TestFprintf' -v，全部 PASS，0 SKIP）

- TestFprint_EnabledByteCount（single_attribute / multiple_attributes / non-string_operands）
- TestFprint_DisabledLocal、TestFprint_DisabledGlobal
- TestFprint_ErrorPrefix / ErrorBody / ErrorReset
- TestFprint_ErrorPartialPrefix / ErrorPartialBody / ErrorPartialReset
- TestFprint_DisabledBodyError
- TestFprintf_EnabledByteCount（formatted_body / utf8_body_counted_by_bytes_not_runes / complex_format_counted_by_bytes）
- TestFprintf_ComplexFormatMatchesFmt
- TestFprintf_DisabledLocal、TestFprintf_DisabledGlobal
- TestFprintf_ErrorPrefix / ErrorBody / ErrorReset
- TestFprintf_ErrorPartialPrefix / ErrorPartialBody / ErrorPartialReset
- TestFprintf_DisabledBodyError

## 全量回归

`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -v ./...`：35 个顶层用例 PASS，0 FAIL，0 SKIP，退出码 0。既有用例未跳过、未削弱断言，全部真实执行；无真实外部服务依赖。
