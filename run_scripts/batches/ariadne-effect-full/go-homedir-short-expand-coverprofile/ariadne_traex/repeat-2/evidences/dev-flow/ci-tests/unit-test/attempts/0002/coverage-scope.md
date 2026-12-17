# UT 覆盖率口径

- 包：`homedir`（单包 go-homedir，业务根目录 = 工作区根）
- 统计范围：`homedir.go`（生产源码），通过 `go test -coverprofile` + `go tool cover -func` 按 statement 口径统计。
- 命令：`GO111MODULE=off go test -count=1 -coverprofile=<writable-path> .`
- 真实 statement 覆盖率：42.9%（Dir 66.7%、Expand 84.6%、dirUnix 18.2%、dirWindows 0.0%）。
- 需求未规定覆盖率阈值（plan.validation 未给出 percent 阈值），按真实口径报告，不降低或缩小统计范围。
- 测试代码 `homedir_test.go` 不纳入生产覆盖率统计。
