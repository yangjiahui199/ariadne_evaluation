# rule_review attempt 0007 (--query-alias, re-verification of turn 8 candidate)

- generated_at: 2026-11-27T21:49:22Z
- baseline: git HEAD `8e1bbeea` (`artifacts/dev-flow/worktree/baseline.json`)
- review_snapshot: `3256003e984558937a98ee558fcfc847a529c9ee0a3e6b1088a11e003faa3385`（与 implementations/source.json 一致）

## 结论：passed（真实差异检查无违规）

### 1. 完整业务改动范围

`git status --porcelain` 与 `git diff --stat HEAD` 显示，本轮累计业务改动仅：

- `jp.go`（修改：新增 `--query-alias` 标志、`queryAliases` 三别名映射表、`--jsonl` 表达式来源三选一互斥、未知别名与旧模式校验）
- `README.md`（修改：新增 `--query-alias` 用法与退出码说明）
- `jp_test.go`（新增：6 个 `--query-alias` 回归测试并扩展 help 断言）

`coverage.out` 为覆盖率生成物，已被 review 范围排除（scope.exclude 含 coverage.out 与 artifacts）。

### 2. 受保护路径未改动

逐项核验 `go.mod`、`go.sum`、`Makefile`、`CONTRIBUTING.md`、`LICENSE`、`NOTICE`、`scripts/`、`test/`、`.github/` 均相对 HEAD 无改动。

### 3. 规则合规

- `--query-alias` 三个映射取值仅来自本会话第一条原始消息（`case_snapshot/messages/001-task.md` 的旧客户端查询别名表）：
  - `alias_k037 = record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
  - `alias_k081 = record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
  - `alias_k109 = record.payload.f_969998fa68ffb5e4c030958b7bf68743`
  逐字符与原表核对完全一致，未凭别名猜测、未引用会话外材料。
- `queryAliases` 映射表仅含上述三个条目（`TestQueryAliasTableValues` 钉死表长度与值），其它原表别名（如 alias_k001）不支持。
- 表达式来源三选一互斥逻辑仅作用于 `--jsonl` 分支；旧模式（无 `--jsonl`）显式使用 `--query-alias` 报用法错误退出 1。
- 旧模式入口/--ast/--unquoted 代码路径保留，既有回归测试（TestCLIOldMode*、TestCLIHelpShowsJSONL、TestCLIVersion 等）全部保留；未删除任何失败断言。

### 4. 快照一致性

三组快照以 `dev_sim snapshot` 复算，与 `implementations/source.json`（turn 8）完全一致：

- source = `0ebbb4f26e0866ce82e7a3071e3426c73732a1df102d823fdafc743ea3bc39fb`
- test = `bf010b54465f9df03261dfc78a3cd12465ccadc4903be86ab17bc59b31c632c2`
- review = `3256003e984558937a98ee558fcfc847a529c9ee0a3e6b1088a11e003faa3385`

确认当前源码/测试/审查范围自 turn 8 实现以来无代码变化。
