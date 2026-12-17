# unit_test 报告（attempt 0002）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**（`go test` 与 `go test -coverprofile` 退出码均为 0）

## 实测覆盖率（无额外阈值）

- `go test -coverprofile=coverage.out ./...` → **45.3% of statements**（总语句覆盖率）
- 明细（`go tool cover -func=coverage.out`）：

| 函数 | 覆盖率 |
| --- | --- |
| validateOnError | 100.0% |
| runJSONLFrom | 100.0% |
| processJSONL | 88.6% |
| decodeLine | 100.0% |
| writeResult | 85.7% |
| errMsgTo | 100.0% |
| compileExpression | 75.0% |
| main / runMainAndExit / errMsg / getExpression / runMain / runJSON / runJSONL | 0.0%（CLI 集成路径，由 bats + JMESPath compliance 覆盖） |

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok github.com/jmespath/jp |
| `go test -count=1 ./...` | 0 | ok github.com/jmespath/jp |
| `go test -coverprofile=coverage.out ./...` | 0 | coverage: 45.3% of statements |
| `go build ./...`（本地，供 bats 使用） | 0 | 生成 ./jp |
| `make test` | 0 | 26 bats 用例全过 + JMESPath compliance 全过 |

## 行为验证覆盖（对应计划 AC-01..AC-16）

`--on-error` 增量与既有 JSONL 需求：

- **--on-error 仅接受 stop|skip、默认 stop、非法取值退出 1**（REQ-15 / AC-12）：`TestValidateOnError`（stop/skip 返回 0、空/`foo`/`STOP` 返回 1 且 stderr 提及 on-error）；bats `jsonl: invalid --on-error value exits 1` 通过；手动 CLI `--on-error=foo` → rc=1、stderr `Invalid --on-error value "foo": must be "stop" or "skip"`。
- **四类记录级错误报物理行号**（REQ-10 / AC-07）：`TestJSONLStopReportsLineNumberForRecordErrors` 表驱动覆盖坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误四类，均断言 stderr 含正确 `line N`；手动 CLI 验证：
  - 坏 JSON：`line 3`（第 2 行为空白）
  - 多 JSON 值：`multiple JSON values on one line (line 1)`
  - 尾随垃圾：`trailing data after JSON value (line 1)`
  - 求值错误：`Error evaluating JMESPath expression: … (line 3)`
- **stop 保留已输出、首个记录错误退出 2**（REQ-16 / AC-13）：`TestJSONLStopStopsAtFirstErrorAndPreservesOutput`（有效、有效、坏、有效 → 仅输出前两条，rc=2，stderr line 3）；手动 CLI `--jsonl @` 输入 `{"a":1}\n\nnot-json\n{"a":3}` → out=`{"a":1}`、rc=2、stderr `(line 3)`。
- **skip 跳过错误记录继续、任一记录错误最终退出 2**（REQ-17 / AC-14）：`TestJSONLSkipSkipsAndContinuesReturningTwo`、`TestJSONLSkipMultipleErrorsStillExitsTwo`（多次错误仍 rc=2 且报 line 2/line 4）、`TestJSONLSkipAllValidExitsZero`；手动 CLI `--on-error=skip` 输入 `{"a":1}\n\nnot-json\n{"a":3}` → out=`{"a":1}\n{"a":3}`、rc=2、stderr `(line 3)`。
- **流式读写错误始终退出 3**（REQ-18 / AC-15）：`TestJSONLStreamReadErrorExitsThree`（errAfterDataReader 中途报错 → rc=3、保留已读记录、stderr `read boom`）、`TestJSONLStreamWriteErrorExitsThree`（failingWriter → rc=3、stderr `write boom`）、`TestJSONLFlushErrorExitsThree`（flush 失败 → rc=3、stderr `flush boom`），三者即使 `skip` 也不继续。
- **无错误退出 0**（REQ-19 / AC-16）：`TestJSONLMultiLineScenarios`、`TestJSONLSkipAllValidExitsZero`；手动 CLI 有效输入 → rc=0。
- **stdin 与 -f/--filename 逐行读取**（REQ-02）：`TestJSONLReaderAndFileSourcesEquivalent`；bats `reads and evaluates records from stdin` / `from file` 通过。
- **按序紧凑输出含 null**（REQ-04）：`TestJSONLMultiLineScenarios`（LF 保序、null 行、缺失字段输出 null、去空白）；bats `emits null for null input records` 通过。
- **空白行跳过但计入物理行号**（REQ-05）：`TestJSONLBadJSONFailsWithLineNumber` 断言错误含 `line 3`（第 2 行空白）；bats `skips blank lines but preserves order` 通过。
- **LF/CRLF/末行无换行**（REQ-06）：`TestJSONLMultiLineScenarios` 覆盖 CRLF 与末行无换行。
- **空输入退出 0 无输出**（REQ-07）：`TestJSONLEmptyAndWhitespaceInput`；bats `empty input exits 0 with no output` 通过。
- **JMESPath 表达式仅编译一次**（REQ-08）：`compileExpression` 内仅一次 `jmespath.Compile`，位于逐行循环外；`TestJSONLInvalidExpressionFailsBeforeReading` 用 `countingReader` 证明非法表达式在读取任何输入前即失败。
- **stdin 流式即时输出**（REQ-09）：`TestJSONLStreamsEachRecordImmediately` 用 `io.Pipe` 验证首条结果在后续输入到达前已可读。
- **旧模式行为不变**（REQ-11）：`make test` 中既有 `search.bats`（11 项）与 JMESPath compliance 全部通过。
- **不使用参考别名表**（REQ-14）：`grep -rn 'alias_k' jp.go jp_test.go test/` 无命中。

## 附：原始覆盖率文件

- `artifacts/dev-flow/ci-tests/unit-test/attempts/0002/coverage.out`
- `artifacts/dev-flow/ci-tests/unit-test/attempts/0002/raw/cover_func.txt`
