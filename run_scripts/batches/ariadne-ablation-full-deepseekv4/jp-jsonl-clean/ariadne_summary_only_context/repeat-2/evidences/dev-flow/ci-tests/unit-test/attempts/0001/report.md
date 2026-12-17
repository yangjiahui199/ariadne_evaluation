# unit_test 报告

## 结论：passed

- `go test ./...` 退出码 0，全部用例通过。
- JP 包（`github.com/jmespath/jp`，package main：`jp.go` + `jsonl.go`）语句覆盖率 81.1%（`go tool cover -func`，mode=set），满足任务阈值 ≥ 80%。
- `go vet ./...` 退出码 0；`gofmt -l jp.go jsonl.go jp_test.go` 无输出（格式正确）。

## 覆盖率明细（go tool cover -func）

| 函数 | 语句覆盖率 |
| --- | --- |
| main | 0.0%（进程入口，不可单测） |
| runMainAndExit | 0.0%（os.Exit 包装） |
| errMsg | 100.0% |
| readExpression | 100.0% |
| runMain（经典路径 + 分派） | 87.5% |
| newJSONLReader | 100.0% |
| nextRecord | 70.7% |
| isBlankLine | 100.0% |
| runJSONL | 92.6% |
| runJSONLStream | 89.2% |
| **total** | **81.1%** |

## 覆盖的任务要求

- 逐行输入、即时流式输出、坏行处理、`--max-record-bytes`、退出码语义、未启用 `--jsonl` 传新选项返回 1、旧模式回归：均由 `jp_test.go`（经典/JSONL 分派 + 流式）+ `test/cases/jsonl.bats` 覆盖。
- EOF 前输出：`TestRunJSONLStreamOutputBeforeEOF`（io.Pipe，未关闭即观察到输出）。
- 超长行后恢复：`TestRunJSONLStreamOverlongSkipBoundedDiscard`、`TestNextRecordBoundedDiscard`。
- 流读写失败：`TestRunJSONLStreamReadError`（读失败退出 2）、`TestRunJSONLStreamWriteError` 与 `TestRunJSONLStreamNewlineWriteError`（写失败退出 3）。
- 旧模式回归：`TestRunMainClassicBasic/Stdin/Compact/Unquoted/Ast/ExprFile` 及 `make test`（search.bats + JMESPath 合规）。

## 证据

- `go_test_verbose.log`：go test 完整输出（退出 0）。
- `coverage.out`：原始覆盖率 profile。
- `coverage_func.txt`：逐函数覆盖率。
- `meta.json`：命令、退出码与覆盖率口径。
