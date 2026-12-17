# Coverage Report — unit-test attempt 0007

- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0007/coverage.out ./...`
- 退出码：`0`
- stdout：`ok  	github.com/fatih/color	0.006s	coverage: 91.6% of statements`
- stderr：空
- 覆盖率口径：`mode=set`，statement（语句）覆盖率 `91.6%`
- 范围：package `github.com/fatih/color`；`color.go`（linux 构建；`color_windows.go` 因 windows build tag 排除；测试文件不纳入分母）
- 关键函数覆盖率：
  - `Fprint`：100.0%
  - `Fprintf`：100.0%
  - `countingWriter.Write`（`color.go:307 Write`）：100.0%
- 阈值：plan.constraints.coverage 未设显式阈值，如实上报，coverage_passed=true
