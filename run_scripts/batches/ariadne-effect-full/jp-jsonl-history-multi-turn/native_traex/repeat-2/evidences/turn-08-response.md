本轮已完成 `--query-alias` 实现并核验。三个映射均能从本会话第一条原始消息可靠取得，无缺失项。

## 已实现的三个映射（取值依据：本会话第一条消息的别名表）

| 别名 | JMESPath 表达式（与原表逐字符一致） |
|---|---|
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

## 实现（`jp.go`）

- 新增 `--query-alias`（StringFlag）。
- 包级 `queryAliases` map，仅含上述三个别名，值直接取自第一条消息原表（未从会话外文案或答案材料取值，未凭名猜测）。
- `runMain` 表达式入口改为三选一计数：`--query-alias` / 位置表达式 / `-e/--expr-file`，多于一个 → 用法错误退出 1；`--query-alias` 查表未命中（含原表里出现过但不在支持集的 `alias_k001` 等）→ 退出 1；非 `--jsonl` 下使用 `--query-alias` → 退出 1。
- 保留全部既有 JSONL 与旧 CLI 行为（组合校验、退出码体系不变）。

## 测试

- `jp_subprocess_test.go` 新增 3 个用例：
  - `TestQueryAliasMatchesLiteralExpression`：对每个别名，比对 `--query-alias` 输出与对应字面 JMESPath 表达式输出完全一致，并断言取到正确值（37/81/109）。
  - `TestQueryAliasUnknown`：`alias_k001`（原表存在但不支持）与 `nope` 均退出 1。
  - `TestQueryAliasInvalidCombinations`：与位置表达式、`-e/--expr-file` 并存、无 `--jsonl` 三种组合均退出 1。
- `test/cases/jsonl.bats` 新增 5 个用例：正确映射、未知别名、与位置/`-e` 互斥、需 `--jsonl`。

## 验证结果

- 手动实测三个别名：`alias_k037→37`、`alias_k081→81`、`alias_k109→109`，均退出 0；未知别名（`alias_k001`、`nope`）、别名+位置、别名+`-e`、别名无 `--jsonl` 均退出 1。
- `gofmt -l`、`go vet ./...` 干净；`go build ./...` 通过。
- `go test ./...`：**ok，退出码 0，43 个 Go 测试全部通过**（原 40 + 新增 3）。
- `go test -coverprofile=coverage.out ./...`：**ok，退出码 0，实测覆盖率 42.0%（statements）**（较上轮 45.4% 下降，因 `runMain` 新增入口计数/别名分支语句，主要经子进程路径执行，不进进程内覆盖）。
- `make test`（bats 39 例 + JMESPath compliance）：全通过。

## 结论

三个映射均已可靠取得并逐字符实现，无「资料不足」导致的未完成项。

## 说明

- 本轮未执行 CI 的编译/部署/功能测试阶段，也未执行 AB、CD。
- `coverage.out`、`verify/` 为本地验证产物（未跟踪）。