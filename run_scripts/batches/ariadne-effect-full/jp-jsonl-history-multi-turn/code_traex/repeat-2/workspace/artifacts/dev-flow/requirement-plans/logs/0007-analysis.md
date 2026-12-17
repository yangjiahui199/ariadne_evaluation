# turn 7 验证/对账分析

## 本轮 task

核验累计提出的 JSONL 需求与真实实现、检查完整业务改动范围、复跑本地 UT 与覆盖率并保存真实输出/退出码、报告实测覆盖率、修复回归；只验证已提出需求、不追加功能；不执行 CI 编译/部署/功能测试，不执行 AB/CD。

## 结论

- 累计有效需求 R-001..R-039 全部保留，本轮无新增/删除/放宽。
- 真实实现与需求一一对应，未发现偏离或缺漏。
- 完整业务改动范围：`jp.go`、`README.md`、`jp_test.go`（新增）；`go.mod`/`go.sum`/`test/`/`Makefile`/`scripts/`/`.github/` 等均未改动。
- 未发现回归，无需修改代码。
- 对账 turn 6 完成记录：T-025..T-029 与 T-010 由 pending 改为 implemented；invalidated_nodes 置空。

## 需求 ↔ 实现核验

| 需求 | 实现落点 | 核验 |
| --- | --- | --- |
| R-001/R-002/R-003/R-004/R-005/R-006/R-007/R-008/R-009 | runJSONL / processJSONL / readRecordLine | jp.go:193-355，逐行读取、紧凑输出、null 输出、空白行跳过、LF/CRLF/末行无换行、空输入、单次编译、流式输出 |
| R-010/R-014..R-018 | runMain / processJSONL | 坏 JSON/多值/尾随垃圾/求值错误报物理行号；on-error stop/skip；流读写错误退出 3；退出码 0/1/2/3 |
| R-019..R-026 | runMain / readRecordLine | --max-record-bytes 默认 1048576、范围校验、原始字节长度不含 LF/CRLF、N/N+1 边界、空白行先查长度、超长行 stop/skip、旧模式显式标志退出 1 |
| R-027..R-030 | jp_test.go | 真实子进程流式、skip 超长行恢复、临时目录/子进程清理、保留旧套件 |
| R-031..R-039 | runMain:96-114、runJSONL:193、README.md、jp_test.go | 位置/expr-file 入口、两者冲突退出 1、语法错误退出 1、--ast/--unquoted+--jsonl 退出 1、--unquoted=false 不触发、README JSONL 章节、组合冲突测试 |

## 业务改动范围（git）

```
README.md | 60 ++++++++++++++++
jp.go     | 231 ++++++++++++++++++++++++++++++++++++++++++++++++++++--
 2 files changed, 287 insertions(+), 4 deletions(-)
jp_test.go (新增，未跟踪，63 个测试)
```

`go.mod`、`go.sum`、`test/`、`scripts/`、`Makefile`、`.github/` 等受保护路径均未改动。

## 本轮实测输出与退出码（-count=1，无缓存）

- `go test ./...` → 退出码 0；`ok github.com/jmespath/jp 0.564s`（63 个测试全部通过）
- `go test -coverprofile=coverage.out ./...` → 退出码 0；`coverage: 37.5% of statements`
- `go vet ./...` → 退出码 0（干净）
- `gofmt -l jp.go jp_test.go` → 无输出（退出码 0，无格式问题）
- `go tool cover -func=coverage.out` → 实测语句覆盖率 37.5%

详细原始输出保存在同目录：`go-test.log`、`go-test-cover.log`、`cover-func.log`、`go-vet.log`、`gofmt.log`，退出码保存在对应 `*.exit` 文件。

## 覆盖率明细（实测，不设阈值）

| 函数 | 覆盖率 |
| --- | --- |
| main | 0.0%（由 CLI 子进程 exec 覆盖，进程内不统计） |
| runMainAndExit | 0.0%（同上） |
| errMsg | 0.0%（同上） |
| runMain | 0.0%（同上） |
| runJSONL | 0.0%（同上） |
| processJSONL | 95.2% |
| readRecordLine | 82.1% |
| **total（statements）** | **37.5%** |

## 回归结论

未发现回归；gofmt/go vet 干净；`go test ./...` 63 个测试全过。本轮未追加功能、未修改业务源码。
