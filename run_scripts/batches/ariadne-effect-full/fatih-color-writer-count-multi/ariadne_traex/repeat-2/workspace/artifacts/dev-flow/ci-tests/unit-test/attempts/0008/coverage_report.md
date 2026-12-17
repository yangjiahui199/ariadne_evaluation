# Coverage — Color.Fprint / Color.Fprintf 累计交付复核

## 命令

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0008/coverage.out ./...
go tool cover -func=artifacts/dev-flow/ci-tests/unit-test/attempts/0008/coverage.out
```

## 结果

- `go test -cover` 退出码：`0`，输出 `ok github.com/fatih/color 0.006s coverage: 91.6% of statements`
- `go tool cover -func` total：`(statements) 91.6%`

## 关键函数语句覆盖率

- `Fprint`（color.go:283）：100.0%
- `Fprintf`（color.go:364）：100.0%
- `countingWriter.Write`（color.go:307）：100.0%
- `SetWriter`（color.go:222）：100.0%
- `UnsetWriter`（color.go:233）：100.0%

## 口径

- 覆盖 scope：package `github.com/fatih/color`，`color.go`（linux 构建；`color_windows.go` 因 windows build tag 不计入；`_test.go` 不计入分母）。
- mode：`set`（Go 默认）。
- 阈值：plan.constraints.coverage 无显式阈值，如实上报 91.6%，coverage_passed=true。
