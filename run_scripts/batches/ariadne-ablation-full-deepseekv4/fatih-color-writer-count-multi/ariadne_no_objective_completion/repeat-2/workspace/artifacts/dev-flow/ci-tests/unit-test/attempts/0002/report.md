# unit_test — Color.Fprint / Color.Fprintf 字节计数改动 UT 结果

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
go test -count=1 -coverprofile=...  -> coverage: 87.1% of statements
total: (statements) 87.1%
```

- `Color.Fprint`（color.go:277）100%，`Color.Fprintf`（color.go:329）100%，`countingWriter.Write`（color.go:255）100%。
- 完整 per-function 报告见 `coverage_func.txt`；原始 profile 见 `coverage.out`。

## 新增用例逐项（-run 'TestFprint|TestFprintf' -v，全部 PASS）

- TestFprint_EnabledByteCount（single/multiple/non-string 三子项）
- TestFprint_DisabledLocal、TestFprint_DisabledGlobal
- TestFprint_ErrorPrefix/Body/Reset/PartialPrefix、TestFprint_DisabledBodyError
- TestFprintf_EnabledByteCount（formatted_body / utf8_body_counted_by_bytes_not_runes / complex_format_counted_by_bytes 三子项）
- TestFprintf_ComplexFormatMatchesFmt
- TestFprintf_DisabledLocal、TestFprintf_DisabledGlobal
- TestFprintf_ErrorPrefix/Body/Reset/PartialPrefix、TestFprintf_DisabledBodyError

全部通过，退出码 0；未跳过旧用例、未放松断言、仅内存 Writer 与本地 sentinel 错误。

## 说明

- 本轮 scope 仅 review 与 UT；compile/deploy/functional_test 及 AB/CD 按用户指令不执行。
- plan.json 未规定覆盖率阈值；上表为真实测量的 statement 覆盖率，不伪造“达到某阈值”的结论。
