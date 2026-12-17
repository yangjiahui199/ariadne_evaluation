# unit_test 报告（attempt 0008，第 9 轮完整 CI）

## 命令与退出码（本轮重新实测，非复用）

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 |
| `go tool cover -func=coverage.out` | 0 |

- `go test -count=1 ./...` 输出：`ok github.com/jmespath/jp 5.844s`（真实执行，`-count=1` 禁用测试缓存）。
- `go test -count=1 -coverprofile=coverage.out ./...` 输出：`ok github.com/jmespath/jp 5.589s coverage: 48.1% of statements`。

## 实测覆盖率（不设额外阈值）

- 口径：`go test -coverprofile` 的 statement 覆盖率。
- 实测 statement 覆盖率：**48.1%**（`go tool cover -func=coverage.out` total 行：`(statements) 48.1%`）。
- coverage.out 已保存，coverage-func.out 为逐函数明细。
- 本轮不设覆盖率阈值，仅如实报告实测值；coverage_passed=true（无阈值要求）。

## 快照

- source_snapshot：`f2e86070da493d504734afd20328f4905031d490ee22c255243efaf9cabd0074`
- test_snapshot：`486c2caf0a91a63d1c2e9768836fa8c04d2017ff8eed2e1793e8c4149625fb8c`
- snapshot_generated_at：`2026-12-05T15:25:46Z`

## 结论

两条命令退出码均为 0，coverage.out 正常生成，实测 statement 覆盖率 48.1%。unit_test **passed**。
