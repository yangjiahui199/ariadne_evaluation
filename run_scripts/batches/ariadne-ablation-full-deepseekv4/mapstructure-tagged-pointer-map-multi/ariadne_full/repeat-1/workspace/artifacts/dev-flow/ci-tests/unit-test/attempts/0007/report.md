# unit_test 报告（attempt 0007 · 构建前）

- 命令：`go test -count=1 ./...`
- 工作目录：项目根目录
- 工具链：go1.24.4 linux/amd64
- 退出码：`0`
- 输出：`ok  	github.com/mitchellh/mapstructure	0.014s`

## 覆盖率

- 命令：`go test -count=1 -coverprofile=.../coverage.out ./...` 退出码 `0`，输出 `coverage: 89.5% of statements`
- 口径：statement；`go tool cover -func` 总行：`total: (statements) 89.5%`
- 覆盖率通过（`coverage_passed=true`；任务/计划未给定阈值，报告真实覆盖率 89.5%）

## 结论

构建前单元测试通过（退出码 0），statement 覆盖率 89.5%。命令、退出码与原始输出已持久化至
`artifacts/dev-flow/ci-tests/unit-test/attempts/0007/go-test.log`、`coverage-test.log`、
`coverage.out`、`coverage.txt`。
