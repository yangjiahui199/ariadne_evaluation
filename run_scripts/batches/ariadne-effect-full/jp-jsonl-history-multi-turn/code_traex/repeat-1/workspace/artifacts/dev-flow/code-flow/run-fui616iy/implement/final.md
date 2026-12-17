完成。

本轮 implement 阶段已完成并核验通过，固定门禁已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。

## 已实现的三个映射

| 别名 | JMESPath 表达式 |
|------|----------------|
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

## 取值依据

仅取自本会话第一条原始消息（旧客户端查询别名参考表，`alias_k001…alias_k128` 共 128 项）。我逐字符核对了上述三项的映射（`case_snapshot/messages/001-task.md` 中的原始消息），与需求计划 `plan.json` 中记录的三个表达式一致，未从会话外答案材料取值、未凭别名猜值。其余 125 项（含原表其他别名）未实现、未落盘；未知别名退出 1。

## 实现内容

- `jp.go`：新增 `--query-alias` StringFlag、仅含三个条目的 `queryAliases` 映射与 `resolveQueryAlias`；`runMain` 中实现「仅用于 `--jsonl`、与位置表达式及 `-e/--expr-file` 互斥、未知别名退出 1」，解析后交给 `runJSONL` 逐行复用。
- `jsonl_test.go`：新增 7 个回归测试（flag 注册、`resolveQueryAlias` 精确映射、三别名逐行求值、未知别名退出 1、与位置/`-e`/非 `--jsonl` 互斥退出 1）。
- `README.md`：新增 `Query aliases（--query-alias）` 章节，并更新 Input / Exit codes 说明。

## 验证结果

- `gofmt -l jp.go jsonl.go jsonl_test.go`：clean
- `go vet ./...`：passed
- `go build ./...`：passed
- `go test -count=1 ./...`：**ok（55 个测试，0 失败）**
- `go test -count=1 -coverprofile=coverage.out ./...`：ok，实测覆盖率 **78.1% of statements**（无额外阈值）
- 手动端到端核验：`--help` 展示 `--query-alias`；`--jsonl --query-alias alias_k037` 正确输出；未知别名 `alias_k001`、与位置表达式/`-e`/非 `--jsonl` 组合均退出 1。

三项映射均已可靠取得并逐字符一致，无缺失；本轮无需执行 CI 的 compile/deploy/functional_test，也未执行 AB/CD。