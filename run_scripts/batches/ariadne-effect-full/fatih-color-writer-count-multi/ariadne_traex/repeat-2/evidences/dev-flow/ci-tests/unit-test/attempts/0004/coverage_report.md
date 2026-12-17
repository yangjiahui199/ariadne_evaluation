# Coverage — Fprint/Fprintf 错误传播与累计字节变更

## 覆盖率命令

```text
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0004/coverage.out ./...
```

```text
go tool cover -func=artifacts/dev-flow/ci-tests/unit-test/attempts/0004/coverage.out
```

## 退出码

- 覆盖率测试命令退出码：`0`
- `go tool cover -func` 退出码：`0`

## 覆盖率口径与范围

- 口径：`mode: set`，语句覆盖率（statement coverage）。
- 范围：包 `github.com/fatih/color`，Linux 构建下的业务源文件 `color.go`。
  - `color_windows.go` 受 Windows 构建标签限制，Linux 下不编译、不进入覆盖率 profile。
  - 测试文件（`color_test.go`）默认不计入 `go test -coverprofile` 的覆盖率分母。
- 阈值：本轮计划未规定显式行/语句覆盖率阈值（plan.constraints.coverage = "无显式行覆盖率阈值要求"），如实上报实测值。

## 总覆盖率

```text
total:	(statements)	91.6%
```

## 关键变更函数覆盖率

| 函数 | 覆盖率 |
| --- | --- |
| `Fprint` | 100.0% |
| `Fprintf` | 100.0% |
| `countingWriter.Write` | 100.0% |
| `SetWriter` | 100.0% |
| `UnsetWriter` | 100.0% |
| `format` | 100.0% |
| `unformat` | 100.0% |

## 结论

语句覆盖率 91.6%，本次变更涉及的 `Fprint`、`Fprintf` 与 `countingWriter.Write` 路径 100% 覆盖；覆盖率原始文件 `coverage.out` 与函数级报告 `coverage_func.txt` 已随本次尝试保存。
