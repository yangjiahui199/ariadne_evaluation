# unit_test 子阶段报告（attempt 0001）

- 执行时间（UTC）：2026-12-03T21:09:50Z
- 状态：passed

## 命令与退出码

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go build ./...` | 0 |
| `go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .` | 0 |
| `go test -count=1 -coverprofile=coverage.out .` | 0 |

## 覆盖率（实测口径）

- statement_coverage_percent：91.6%（`go tool cover -func` total statements）
- 关键函数：`floatAddDecimal` 100.0%，`eElement` 88.4%

## 快照

| 名称 | 值 |
| --- | --- |
| source_snapshot | `854dab4f85b8208817ab1b6b663f4ec39e2a7a5c0f105f19ac366c466583daaa` |
| test_snapshot | `8821081863246d7ae327f4e506421e48dffdb45215c40137a348b72ac47da474` |

## 结论

真实 UT 全部通过，覆盖率 91.6%（无既定阈值，报告真实值），unit_test 通过。
