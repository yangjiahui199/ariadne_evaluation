# unit_test 报告（attempt 0003）

- 命令：`go test -count=1 ./...`
- 工作目录：项目根目录
- 工具链：go1.24.4 linux/amd64
- 退出码：`0`
- 输出：`ok  	github.com/mitchellh/mapstructure	0.012s`

## 覆盖率

- 采集命令：`go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0003/coverage.out ./...` 与 `go tool cover -func=artifacts/dev-flow/ci-tests/unit-test/attempts/0003/coverage.out`
- 口径：statement（`go tool cover -func` total）
- statement 覆盖率：`89.5%`
- 覆盖率阈值：任务/计划未给定（`validation.local_commands` 仅要求 `go test -count=1 ./...`），按 stages.md「没有给定阈值时报告真实覆盖率」记录实测值，不编造阈值达标。
- `coverage_passed`：true（无阈值，实测采集成功）。

## 结论

单元测试通过（退出码 0），命令、退出码、原始输出与覆盖率已持久化。
