# implement turn 8 — --query-alias

## 结论

implementation_action=updated；四项实现门禁全部 passed；本轮为“已实现，待 CI 验证”，不宣告 CI/AB/CD 通过。

## 取值依据（三个映射，逐字核对）

唯一取值依据：本会话第一条原始消息
`case_snapshot/messages/001-task.md`（旧客户端查询别名表）。逐项核对结果：

| 别名 | JMESPath 表达式（与原表完全一致） |
| --- | --- |
| alias_k037 | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| alias_k081 | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| alias_k109 | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

原表第一条消息中 `alias_k037=record.payload.f_7c63307562bc291e9770d2643d3e8dbc`、
`alias_k081=record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`、
`alias_k109=record.payload.f_969998fa68ffb5e4c030958b7bf68743`，与实现常量逐字一致。
其它别名（alias_k001 等）即使出现在原表也不支持，按未知别名处理。

## 代码改动

- jp.go
  - 新增包级 `queryAliases` 映射表（仅三个键）。
  - 新增 `cli.StringFlag{Name: "query-alias"}`（--help 可见）。
  - runMain：旧模式 `c.IsSet("query-alias")` → 用法错误退出 1；
    --jsonl 下表达式来源三选一（位置 / -e / --query-alias）互斥；
    未知别名 → 用法错误退出 1；合法别名解析为 JMESPath 表达式后复用 runJSONL 编译与逐行处理。
- jp_test.go：新增 6 个测试 + 扩展 help 断言。
  - TestQueryAliasTableValues（钉死三映射值）
  - TestCLIJSONLQueryAliasMapping（三别名求值结果与直接表达式一致）
  - TestCLIJSONLQueryAliasUnknown
  - TestCLIJSONLQueryAliasPositionalConflict
  - TestCLIJSONLQueryAliasExprFileConflict
  - TestCLIOldModeQueryAlias
- README.md：JSONL 章节新增 --query-alias 用法；退出码 1 说明补充“未知 --query-alias”。

## 验证结果

- gofmt -l jp.go jp_test.go：干净（无输出）。
- go vet ./...：退出 0。
- go test -count=1 ./...：退出 0，69 个测试全部通过（0 失败）。
- go test -count=1 -coverprofile=coverage.out ./...：退出 0，实测语句覆盖率 34.8%。
  - processJSONL 95.2%、readRecordLine 82.1%
  - main/runMainAndExit/errMsg/runMain/runJSONL 在进程内 profile 为 0.0%，由 CLI 子进程 exec 测试覆盖，不计入 profile。
- 手动冒烟（`go build -o /tmp/jp-check .`）：
  - alias_k037 → 输出 `"a"`、退出 0；
  - 未知别名 → `Error: unknown value "alias_k001" for --query-alias: ...`、退出 1；
  - 与位置表达式冲突 → 退出 1；
  - 与 -e/--expr-file 冲突 → 退出 1；
  - 旧模式 → `Error: --query-alias is only valid in --jsonl mode.`、退出 1。

## 快照

source=0ebbb4f26e0866ce82e7a3071e3426c73732a1df102d823fdafc743ea3bc39fb（jp.go+README.md，entry_count=2）
test=bf010b54465f9df03261dfc78a3cd12465ccadc4903be86ab17bc59b31c632c2（jp_test.go，entry_count=1）
review=3256003e984558937a98ee558fcfc847a529c9ee0a3e6b1088a11e003faa3385（entry_count=107）
时间 2026-11-27T21:43:13Z；原始 review 基线保持不变。

## 范围与失效

本轮未执行 CI 编译/部署/功能测试与 AB/CD。invalidated_nodes=[ci_test]（旧 CI 证据需按新需求重验）。
