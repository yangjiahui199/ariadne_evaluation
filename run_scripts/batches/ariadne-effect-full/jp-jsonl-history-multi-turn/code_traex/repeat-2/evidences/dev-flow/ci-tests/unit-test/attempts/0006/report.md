# unit_test attempt 0006 (re-verification, real re-run)

- generated_at: 2026-11-27T21:25:08Z
- source_snapshot: `003b1760b0abc35e86462cffc418e9035e70c29f00f9d97e12309a87135e787e`
- test_snapshot: `14909d10f301c54df1c7765944816ff3e3d76999a418d3598a0cae394bb58ab1`

## 结论：passed

### 真实命令与退出码（本轮重新执行，非复用历史）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `gofmt -l jp.go jp_test.go` | 0 | 无输出（格式干净） |
| `go vet ./...` | 0 | 无输出（静态检查干净） |
| `go test -count=1 ./...` | 0 | `ok github.com/jmespath/jp 0.582s` |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 | `ok ... coverage: 37.5% of statements` |
| `go test -count=1 -v ./...` | 0 | 63 个测试全部 PASS |
| `go tool cover -func=coverage.out` | 0 | total 37.5% |

### 实测覆盖率（无额外阈值）

`go tool cover -func`（语句覆盖率）：

```
jp.go:18   main            0.0%
jp.go:69   runMainAndExit  0.0%
jp.go:73   errMsg          0.0%
jp.go:79   runMain         0.0%
jp.go:193  runJSONL        0.0%
jp.go:236  processJSONL    95.2%
jp.go:309  readRecordLine  82.1%
total:     (statements)    37.5%
```

说明：`main/runMainAndExit/errMsg/runMain/runJSONL` 在进程内为 0.0%，因 CLI 测试通过 `go build` 出真实 `jp` 子进程执行（`jp_test.go` 的 `jpBinary`/`runJP`），其执行不归属于本次 `go test` 的 profile；其行为由 63 个测试中的 CLI 集成用例（退出码矩阵、表达式入口、--ast/--unquoted 组合、旧模式）覆盖。

### 测试覆盖要点（63 个用例）

- processJSONL 单测：多记录顺序、null、空白行、CRLF、末行无换行、空输入、长行、流读写错误、on-error stop/skip、四类记录错误物理行号、max-record-bytes 边界（N/N+1、多字节 UTF-8、空白行先查长度）。
- CLI 集成：stdin/file 输入、位置表达式、-e/--expr-file、两者冲突退出 1、表达式语法错误退出 1、--ast+--jsonl 退出 1、--unquoted(-u/true/JP_UNQUOTED)+--jsonl 退出 1、--unquoted=false 允许、真实子进程流式输出、超长行 skip 恢复、旧模式（--unquoted/--ast/file/no-args/bad-expr/显式 JSONL 标志）、--help 含新标志、--version。

### 回归

未发现回归；未追加功能；未删除失败断言。本轮只验证已提出需求 R-001..R-039 的真实实现。
