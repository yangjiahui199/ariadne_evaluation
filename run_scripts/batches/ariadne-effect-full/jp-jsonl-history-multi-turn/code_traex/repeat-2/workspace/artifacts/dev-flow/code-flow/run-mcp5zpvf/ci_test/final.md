完成。

**已实现的三个映射**（取值依据仅限本会话第一条原始消息 `case_snapshot/messages/001-task.md` 的旧客户端查询别名表，逐字符核对一致）：

| 别名 | JMESPath 表达式 |
| --- | --- |
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

`queryAliases` 表仅含这三个条目，其它原表别名（如 alias_k001）不支持；`--query-alias` 仅用于 `--jsonl`，与位置表达式及 `-e/--expr-file` 互斥，未知别名或无效组合退出 1，旧模式退出 1。

**验证结果**：
- `go test ./...` → 退出 0，69 个测试全部通过
- `go test -coverprofile=coverage.out ./...` → 退出 0，实测语句覆盖率 **34.8%**（processJSONL 95.2%、readRecordLine 82.1%；main/runMain/runJSONL/errMsg 由 CLI 子进程 exec 覆盖，不计入 profile；无阈值要求）
- `gofmt -l`、`go vet ./...` 均干净
- 手工 smoke：三别名求值正确；未知别名/位置冲突/`-e` 冲突/旧模式均退出 1
- 三组快照复算与实现记录一致（source=`0ebbb4f2…`、test=`bf010b54…`、review=`3256003e…`）
- 本轮按任务要求不执行 CI 编译/部署/功能测试，也不执行 AB/CD

固定结果文件已写入 `artifacts/dev-flow/ci-tests/result.json`：`{"conclusion": "succeeded"}`。