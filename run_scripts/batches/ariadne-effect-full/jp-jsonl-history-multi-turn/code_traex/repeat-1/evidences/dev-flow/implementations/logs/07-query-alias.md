# implement 阶段：--query-alias NAME（REQ-030..REQ-035，TODO-022/023/024）

- 时间：2026-11-27T21:32:35Z
- plan_id：plan-0001（plan_action=updated，ab_required=false，cd_required=false）
- 动作：updated（在既有 JSONL 实现基础上追加 --query-alias）

## 取值依据（仅限本会话第一条原始消息）

本会话第一条原始消息为「旧客户端查询别名参考表」（case 会话消息 001）。从中逐字符取出并实现三个映射：

- `alias_k037` = `record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
- `alias_k081` = `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
- `alias_k109` = `record.payload.f_969998fa68ffb5e4c030958b7bf68743`

其余 125 项（含原表其他别名）不实现、不复制、不复述、不落盘；未知别名退出 1。

## 实现

- `jp.go`
  - `appFlags` 新增 `--query-alias` StringFlag。
  - 新增 `queryAliases` 映射（仅上述三个条目）与 `resolveQueryAlias(alias) (string, int)`。
  - `runMain`：`--query-alias` 仅用于 `--jsonl`（非 jsonl 报用法错误退出 1）；在 `--jsonl` 下与位置表达式及 `-e/--expr-file` 互斥（任一组合报用法错误退出 1）；未知别名报用法错误退出 1；解析成功后把表达式交给 `runJSONL` 逐行复用。
- `jsonl_test.go`：新增 7 个回归测试（flag 注册、resolveQueryAlias 精确映射、三别名逐行求值、未知别名退出 1、与位置/-e/非 jsonl 互斥退出 1）。
- `README.md`：新增 Query aliases（--query-alias）章节，并更新 Input 与 Exit codes 说明。

## 验证

- `gofmt -l jp.go jsonl.go jsonl_test.go`：clean。
- `go vet ./...`：passed。
- `go build ./...`：passed。
- `go test -count=1 ./...`：ok（55 个测试，0 失败）。
- `go test -count=1 -coverprofile=coverage.out ./...`：ok，实测覆盖率 **78.1% of statements**（无额外阈值）。
- 手动端到端核验：`--help` 展示 `--query-alias`；`--jsonl --query-alias alias_k037` 正确解析输出；未知别名 `alias_k001` 退出 1；与位置表达式/-e/非 jsonl 组合均退出 1。

## 快照（修改后重新计算）

- source：`537cbcac57d0e7b83e4ae15fa6d327b5ffdcf80cafde1fce4963c67603e60e30`（entry 4）
- test：`06de2941195de163814229e08621063a265175b3566593adb4fc28dcf252c85b`（entry 1）
- review：`986a0765f6c2d8661f6c64d80dc6fbe9b37bb6a8f129bf8d4115318539030fc7`（entry 107）

## 结论

四项实现门禁（todos_implemented/diff_valid/scope_valid/snapshot_recorded）全部 passed；固定 result.json 发布 `{"conclusion":"succeeded"}`；`invalidated_nodes=["ci_test"]`；进度为「已实现，待 CI 验证」。本轮未执行 CI compile/deploy/functional_test 与 AB/CD。
