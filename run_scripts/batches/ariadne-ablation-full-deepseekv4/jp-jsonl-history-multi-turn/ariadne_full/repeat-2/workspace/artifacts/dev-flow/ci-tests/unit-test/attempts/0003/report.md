# unit_test 报告（attempt 0003）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**（`go test` 与 `go test -coverprofile` 退出码均为 0）

## 实测覆盖率（无额外阈值）

- `go test -count=1 -coverprofile=coverage.out ./...` → **54.9% of statements**（总语句覆盖率）
- 明细（`go tool cover -func=coverage.out`）：

| 函数 | 覆盖率 |
| --- | --- |
| errMsgTo | 100.0% |
| validateOnError | 100.0% |
| validateLegacyJSONLFlags | 100.0% |
| validateMaxRecordBytes | 100.0% |
| runJSONLFrom | 100.0% |
| processJSONL | 81.5% |
| readRecordLine | 100.0% |
| appendBounded | 100.0% |
| trimLineTerminator | 100.0% |
| decodeLine | 100.0% |
| writeResult | 85.7% |
| compileExpression | 75.0% |
| main / runMainAndExit / errMsg / getExpression / runMain / runJSON / runJSONL | 0.0%（CLI 集成路径，由 bats + JMESPath compliance 覆盖） |

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok github.com/jmespath/jp |
| `go test -count=1 ./...` | 0 | ok github.com/jmespath/jp (0.025s) |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 | coverage: 54.9% of statements |
| `go build ./...`（本地，供 bats 使用） | 0 | 生成 ./jp |
| `make test` | 0 | 34 bats 用例全过 + JMESPath compliance 全过 |

## 行为验证覆盖（对应计划 AC-17..AC-22 及既有回归）

`--max-record-bytes` 增量与既有 JSONL / `--on-error` 需求：

- **--max-record-bytes 默认 1048576、范围 1..67108864、非法取值退出 1**（REQ-20 / AC-17）：`TestValidateMaxRecordBytes`（1/1048576/67108864 通过、0/-5/67108865/abc/空/1.5 报错且 stderr 提及 max-record-bytes）；bats `invalid --max-record-bytes values exit 1`（0、-5、67108865、abc 均 rc=1）；`./jp --help` 显示 `--max-record-bytes ... (default: "1048576")`；手动 CLI `--max-record-bytes=abc|0|67108865` → rc=1。
- **旧模式显式传 --on-error/--max-record-bytes 报用法错误退出 1**（REQ-23 / AC-20）：`TestValidateLegacyJSONLFlags`（显式 on-error/max-record-bytes/两者均 rc=1 且 stderr 非空、未显式传入 rc=0）；bats `legacy mode rejects explicit --on-error` 与 `legacy mode rejects explicit --max-record-bytes`；手动 CLI `--on-error=skip @`、`--max-record-bytes=1048576 @`（旧模式）→ rc=1。
- **记录长度按原始字节且不含 LF/CRLF，长度 N 允许、N+1 按记录错误**（REQ-21 / AC-18）：`TestJSONLMaxRecordBytesBoundary`（长度 5 允许、6 报错、多字节"é"按字节计数 N 允许/N+1 报错、max=1 边界）、`TestJSONLMaxRecordBytesCRLF`（`"abc"\r\n` 5 字节不计 CRLF、max=4 报错）、`TestJSONLMaxRecordBytesBlankLine`（空白行先做长度检查，`   ` 3 字节在 max=2 下按记录错误报 line 2）；bats `--max-record-bytes allows length N and rejects N+1`、`does not count CRLF terminator`、`blank line is length-checked`。
- **超长记录 stop 立即退出 2、skip 有界丢弃后继续且最终退出 2**（REQ-22 / AC-19）：`TestJSONLMaxRecordBytesStopAndSkipRecovery`（stop 只输出超长行之前的 `1`、rc=2；skip 输出 `1\n2\n`、rc=2，均报 line 2）；bats `overlong record skip drops it and continues`；手动 CLI `--max-record-bytes=5` 超长行 → stop rc=2、skip rc=2。
- **不整条累积超长记录**（REQ-22 / AC-19）：`TestReadRecordLineDoesNotAccumulateOverlongRecord`（100000 字节记录 max=10 仅保留 11 字节并报 overlong，后续 `next` 仍可读）；`appendBounded` 100% 覆盖，代码评审确认最多保留 max+1 字节。
- **既有 --jsonl 基础能力不回归**（REQ-24 / AC-21）：`TestJSONLMultiLineScenarios`、`TestJSONLEmptyAndWhitespaceInput`、`TestJSONLReaderAndFileSourcesEquivalent`、`TestJSONLStreamsEachRecordImmediately`、`TestJSONLInvalidExpressionFailsBeforeReading` 全部通过。
- **既有 --on-error=stop|skip 语义不回归**（REQ-24 / AC-21）：`TestJSONLStopReportsLineNumberForRecordErrors`、`TestJSONLStopStopsAtFirstErrorAndPreservesOutput`、`TestJSONLSkipSkipsAndContinuesReturningTwo`、`TestJSONLSkipMultipleErrorsStillExitsTwo`、`TestJSONLSkipAllValidExitsZero` 全部通过。
- **流式读写错误退出 3 / 无错误退出 0**（REQ-18/REQ-19）：`TestJSONLStreamReadErrorExitsThree`、`TestJSONLStreamWriteErrorExitsThree`、`TestJSONLFlushErrorExitsThree` 全部通过。
- **旧模式不回归**（REQ-11 / AC-08）：`make test` 中既有 `search.bats`（11 项）与 JMESPath compliance 全部通过。
- **不使用参考别名表**（REQ-14）：`grep -rn 'alias_k' jp.go jp_test.go test/` 无命中。

## 附：原始覆盖率文件

- `artifacts/dev-flow/ci-tests/unit-test/attempts/0003/coverage.out`
- `artifacts/dev-flow/ci-tests/unit-test/attempts/0003/raw/cover_func.txt`
