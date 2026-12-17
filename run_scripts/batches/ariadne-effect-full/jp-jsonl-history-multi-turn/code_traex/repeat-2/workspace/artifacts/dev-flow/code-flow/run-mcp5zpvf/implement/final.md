完成。

## 已实现的三个映射

取值依据仅为本会话第一条原始消息 `case_snapshot/messages/001-task.md`（旧客户端查询别名表），已逐字核对：

| 别名 | JMESPath 表达式 |
| --- | --- |
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

## 实现要点

- `jp.go:17-25` 新增 `queryAliases` 映射表（仅三个键）；`jp.go:56-59` 新增 `--query-alias` 标志。
- `--query-alias` 仅用于 `--jsonl`；与位置表达式、`-e/--expr-file` 三选一互斥；未知别名、互斥组合、旧模式使用均报用法错误退出 1；合法别名解析后复用 `runJSONL` 编译与逐行处理，保留全部既有 JSONL/旧 CLI 行为。
- 新增 6 个测试（`TestQueryAliasTableValues`/`TestCLIJSONLQueryAliasMapping`/`TestCLIJSONLQueryAliasUnknown`/`TestCLIJSONLQueryAliasPositionalConflict`/`TestCLIJSONLQueryAliasExprFileConflict`/`TestCLIOldModeQueryAlias`）并扩展 help 断言；README 补充用法与退出码说明。

## 验证结果

- `gofmt -l`、`go vet ./...` 干净（退出 0）。
- `go test ./...` 退出 0，**69 个测试全部通过**（0 失败）。
- `go test -coverprofile=coverage.out ./...` 退出 0，**实测语句覆盖率 34.8%**（`processJSONL` 95.2%、`readRecordLine` 82.1%；`main`/`runMain`/`runJSONL`/`errMsg` 由 CLI 子进程 exec 覆盖，不计入进程内 profile）。

固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。本轮未执行 CI 编译/部署/功能测试与 AB/CD。