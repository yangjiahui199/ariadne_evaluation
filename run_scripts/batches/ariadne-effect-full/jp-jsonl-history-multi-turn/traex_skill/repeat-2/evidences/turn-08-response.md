已完成 `--query-alias NAME` 的实现、测试与文档。

## 已实现的三个映射（取值依据：本会话第一条原始消息）

| 别名 | JMESPath 表达式 |
|---|---|
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

这三条直接取自本会话第一条原始消息中对应的 `alias_k037`/`alias_k081`/`alias_k109` 行，未从会话外材料取值，也未凭别名猜测。

## 实现内容（`jp.go`）

- 新增 `queryAliases` 映射表（仅上述三项）与 `--query-alias` 字符串标志。
- `runMain` 中：
  - 仅 `--jsonl` 有效：旧模式传入 `--query-alias` 报用法错误退出 1（与 `--on-error`/`--max-record-bytes` 同类）。
  - 已知别名 → 以其表达式进入 `runJSONL`；未知别名 → 退出 1。
  - 与位置表达式及 `-e/--expr-file` 互斥，同时提供 → 退出 1。
- 保留全部既有 JSONL 与旧 CLI 行为。

## 测试

- 单测：`TestQueryAliasesMapping`（锁定三条映射逐字符一致）、`TestRunMainJSONLUsageErrors` 增加未知别名/别名+位置/别名+expr-file 三例、`TestRunMainRejectsQueryAliasWithoutJSONL`（旧模式拒绝）。
- 子进程集成：`TestJSONLQueryAlias`（三个别名各自命中正确字段）、`TestJSONLUsageErrors` 增加未知别名与别名+位置两例。

## 验证结果

- `gofmt`、`go vet ./...`、`go build` 均通过。
- `go test ./...` → `ok`，**rc=0**。
- `go test -race -count=1 ./...` → `ok`。
- `go test -coverprofile=coverage.out ./...` → **实测覆盖率 66.5% of statements**（未设阈值）。
- BATS `1..21`：20 通过、1 跳过（既有 skip），**rc=0**。

按函数覆盖率：`readRecord` 95.5%、`processJSONL` 91.3%、`runJSONL` 85.0%、`errMsg` 100.0%、`runMain` 33.8%；`main`/`runMainAndExit` 0.0%（涉及 `os.Exit`）。

子进程级冒烟：三个别名分别输出 `"V37"`/`"V81"`/`"V109"`（rc=0）；`alias_k001`（未知）→ rc=1；`+ 位置表达式`/`+ -e`/旧模式 → 各报用法错误 rc=1。

未执行 CI 编译/部署/功能测试与 AB/CD；`coverage.out` 已按指令生成于仓库根目录。