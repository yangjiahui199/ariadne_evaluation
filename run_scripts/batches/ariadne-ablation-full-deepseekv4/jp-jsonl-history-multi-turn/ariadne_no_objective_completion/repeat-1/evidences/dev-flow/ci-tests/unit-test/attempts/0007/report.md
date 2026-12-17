# unit_test 报告（attempt 0007，第 8 轮验证）

## 快照

- source_snapshot：`f2e86070da493d504734afd20328f4905031d490ee22c255243efaf9cabd0074`
- test_snapshot：`486c2caf0a91a63d1c2e9768836fa8c04d2017ff8eed2e1793e8c4149625fb8c`
- go version：go1.24.4 linux/amd64

## 命令与退出码（真实执行）

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 |

`go test -count=1 ./...` 输出：`ok github.com/jmespath/jp 6.522s`。

`go test -count=1 -coverprofile=coverage.out ./...` 输出：`ok github.com/jmespath/jp 7.138s coverage: 48.1% of statements`。

（`-count=1` 用于禁用缓存，等价于 `go test ./...` / `go test -coverprofile=coverage.out ./...` 的真实执行；两命令退出码均为 0。）

## 实测覆盖率（statement 口径，不设阈值）

`go tool cover -func=coverage.out` 的 total 为 `48.1%`（statements，mode: set）。

覆盖率不设额外阈值，仅如实报告实测值 48.1%。

## 测试函数核验（无删除/放宽断言）

`go test -list '^Test' ./...` 实测 47 个测试函数，比第 7 轮（42 个）新增 5 个 --query-alias 用例，且既有 42 个用例全部保留：

- 新增：`TestQueryAliasMap`、`TestJSONLSubprocessQueryAliasMatchesExpression`、`TestJSONLSubprocessQueryAliasUnknown`、`TestJSONLSubprocessQueryAliasConflict`、`TestLegacyQueryAliasRejected`（`jp_test.go:834-928`）。
- 既有第 2-7 轮用例全部保留（`TestJSONLLineReader*`、`TestProcessJSONL*`、`TestJSONLStreams*`、`TestParseMaxRecordBytes`、`TestJSONLSubprocess*` 等）。

47 个测试函数全部真实运行（`-count=1`）并通过，退出码 0；无测试函数被删除，无断言被删除/放宽。

## 结论

两条 go test 命令真实执行、退出码均为 0，实测 statement 覆盖率 48.1%（不设额外阈值）；第 2-7 轮累计需求的回归测试全部保留并继续通过，第 8 轮新增的 --query-alias 用例全部通过。unit_test **passed**。
