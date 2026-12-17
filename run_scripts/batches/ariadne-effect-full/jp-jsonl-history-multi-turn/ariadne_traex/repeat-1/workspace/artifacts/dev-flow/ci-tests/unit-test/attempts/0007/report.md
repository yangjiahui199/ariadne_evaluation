# unit_test 报告（attempt 0007）

- 状态：passed
- 结论：`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 均退出码 0；实测语句覆盖率 **41.3%**（本轮不设额外阈值，如实报告）。本轮为最新 JP 候选（含 `--query-alias` 与既有 JSONL 能力）的完整 CI 本地 UT 阶段，非复用旧验证。

## 命令与真实退出码

- `go test ./...`：`ok github.com/jmespath/jp 11.637s`，退出码 **0**。
- `go test -coverprofile=coverage.out ./...`：`ok github.com/jmespath/jp 11.661s coverage: 41.3% of statements`，退出码 **0**。
- `go tool cover -func=coverage.out`：total `(statements) 41.3%`，退出码 **0**。

真实输出与退出码见 `commands.log`；原始覆盖率文件见 `coverage.out`；函数级覆盖率明细见 `coverage-report.txt`。

## 覆盖率口径

- 口径：以 `go test -coverprofile=coverage.out ./...` 生成的 `coverage.out` 为准，`go tool cover -func=coverage.out` 报告实际语句覆盖率。
- 实测语句覆盖率：**41.3%**。
- 阈值：无（本轮不设额外阈值，仅如实报告；未为达标而放宽断言、排除被测代码或缩小统计范围）。

## 快照

- source_snapshot：`f2b858aa3409fba59bdf1f3666398b3a2c58a78340b485f1a0487cef486b5bb8`（jp.go + README.md）
- test_snapshot：`6bed46a645b362be30510d5e973042febbd18626ca05397e8da6884064134b80`（jp_test.go、test/cases/search.bats、test/cases/jsonl.bats）
