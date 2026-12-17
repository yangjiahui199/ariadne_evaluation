# unit_test 单测与覆盖率报告

- 时间：2026-12-05T11:25:00Z
- 源码快照：`9f596f01417a19599f26232ea4f5866b6964ffaa019ab22fde1ca1d0c9292cc8`
- 测试快照：`56f10e30205a20a1c0ce099f12987d3b059775f51abfd8225e1c16adfe293dc3`

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test ./...` | 0 | ok github.com/jmespath/jp |
| `go test -count=1 -coverprofile=coverage.out -covermode=set ./...` | 0 | coverage: 83.1% of statements |

## 覆盖率（JP 包，语句覆盖率）

`go tool cover -func=coverage.out` 总计：**83.1%**（>= 80% 门禁，通过）

关键函数语句覆盖率：`appFlags` 100%、`errMsg` 100%、`runMain` 88.5%、`validateJSONLMode` 100%、`readJSONLExpression` 75%、`runJSONL` 89.5%、`streamJSONL` 90.2%、`writeJSONLDiagnostic` 100%、`readJSONLLine` 75.8%、`discardJSONLLine` 85.7%、`parseJSONLLine` 100%。（`main`/`runMainAndExit` 仅包装 `os.Exit`，不属于可单测语义范围。）

## 需求覆盖的四类场景

| 要求场景 | 覆盖用例 |
| --- | --- |
| EOF 前输出 | `TestStreamJSONLIncrementalBeforeEOF`（io.Pipe 保持 stdin 打开，写入首条记录即读到结果） |
| 超长行后的恢复 | `TestReadJSONLLineLargeLineDiscarded`、`TestStreamJSONLSkipOverlongRecovery`、`TestReadJSONLLineBoundary` |
| 流读写失败 | `TestStreamJSONLReadFailure`（failingReader→3）、`TestStreamJSONLWriteFailure`（failingWriter→3） |
| 旧模式回归 | `TestRunMainLegacyBasic/Compact/IndentDefault/Unquoted/FileInput/ExprFile/AST/BadExpression/BadInput/NoArgs/MissingExprFile/MissingInputFile/NewOptionsRejected` |

## 结论

- 单测退出码 0，全部通过。
- JP 包语句覆盖率 83.1% ≥ 80%。
- 状态：**passed**
