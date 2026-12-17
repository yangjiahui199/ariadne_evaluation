# unit_test 报告（attempt 0001）

## 快照

- source_snapshot：`25847531d766b21918c8f6be79b1b3cb68b497e52519b090d61b628155de8455`
- test_snapshot：`5519d24542e2e47132ce9cd4b49a711681c1c73ab415a6468d914ee494de9940`
- go version：go1.24.4 linux/amd64

## 命令与退出码（真实记录）

| 命令 | 退出码 |
| --- | --- |
| `go test ./...` | 0 |
| `go test -coverprofile=coverage.out ./...` | 0 |

`go test ./...` 输出：`ok github.com/jmespath/jp`（首次实跑 0.005s；复跑命中缓存仍为 0）。

`go test -coverprofile=coverage.out ./...` 输出：`ok github.com/jmespath/jp 0.004s coverage: 36.0% of statements`。

## 实测覆盖率（statement 口径，不设阈值）

`go tool cover -func=coverage.out` 的 total 为 `36.0%`（statements，mode: set）。

主要函数覆盖：`processJSONL 82.6%`、`runJSONLStreams 50.0%`、`Next 92.9%`、`newJSONLLineReader 100.0%`、`trimLineEnding 100.0%`、`isBlankLine 100.0%`；未覆盖集中在旧单文档入口 `main/runMain/runSingle/writeResult/errMsg` 与 `Error`（CLI 层，由 bats 用例另行覆盖，不计入 go test 覆盖率）。

覆盖率不设额外阈值，仅如实报告实测值 36.0%。
