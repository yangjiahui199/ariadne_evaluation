# unit_test 报告（attempt 0002）

## 快照

- source_snapshot：`85e0855d3ac6f8e92019d054515d87a0bd21c083db44419f61583be774661470`
- test_snapshot：`7d2db84bc405d9248955522cc492bd1b7972b2de1e2cfc18ee4b252ef673d7e2`
- go version：go1.24.4 linux/amd64

## 命令与退出码（真实记录，`-count=1` 强制重跑）

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 |

`go test -count=1 ./...` 输出：`ok github.com/jmespath/jp 0.004s`。

`go test -count=1 -coverprofile=coverage.out ./...` 输出：`ok github.com/jmespath/jp 0.006s coverage: 44.1% of statements`。

## 实测覆盖率（statement 口径，不设阈值）

`go tool cover -func=coverage.out` 的 total 为 `44.1%`（statements，mode: set）。

主要函数覆盖：`processJSONL 89.2%`、`runJSONLStreams 81.8%`、`newJSONLLineReader 100.0%`、`Next 100.0%`、`trimLineEnding 100.0%`、`isBlankLine 100.0%`；未覆盖集中在 CLI 入口层 `main/runMain/runSingle/writeResult/errMsg/runJSONL`（由 bats CLI 用例另行覆盖，不计入 go test 覆盖率）。

覆盖率不设额外阈值，仅如实报告实测值 44.1%。

## CLI 回归（bats，本地，佐证旧模式与 CLI 层行为）

`go build -o jp .`（退出 0）后运行 `test/vendor/bats/libexec/bats test/cases`：`1..32` 全部 ok（含 21 个 --jsonl/--on-error 用例与 11 个旧 search.bats 用例，其中 1 个 skip），退出码 0。
