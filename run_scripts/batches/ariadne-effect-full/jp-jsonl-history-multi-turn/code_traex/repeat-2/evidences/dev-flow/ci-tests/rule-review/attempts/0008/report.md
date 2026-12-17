# rule_review attempt 0008 (turn 9 最终交付：对最新候选重新 review)

- generated_at: 2026-11-27T22:10:00Z
- baseline: git HEAD `8e1bbeea`（`artifacts/dev-flow/worktree/baseline.json`）
- review_snapshot: `978f4ce3ddce5b4083246fa399a00b860dee6b7f398247b879bc26830ed43570`
- source_snapshot: `0ebbb4f26e0866ce82e7a3071e3426c73732a1df102d823fdafc743ea3bc39fb`
- test_snapshot: `bf010b54465f9df03261dfc78a3cd12465ccadc4903be86ab17bc59b31c632c2`

## 结论：passed（真实差异检查无违规）

本轮 turn 9 不新增功能需求，仅对 turn 8 完成后的最新候选做最终交付验证。以 `dev_sim snapshot --manifest` 复算当前 review 清单，逐文件与受控基线 `artifacts/dev-flow/worktree/baseline.json`（git HEAD `8e1bbeea`）比对。

### 0. review 范围修正说明

turn 9 首次执行 `make build`（`go build ./...`）会重建 gitignored 构建产物 `jp` 二进制，其字节变化会使旧的、包含 `jp` 的 review 快照不再确定。按共享 `worktree_snapshot` 约定（review 排除 coverage/build 输出、运行日志和框架产物），已将 `jp`（gitignored build 输出，与 coverage.out 同类）显式加入 `scope.json` 的 review.exclude，并据此复算 review 快照。业务 source/test 快照不受影响（source=0ebbb4f2、test=bf010b54 复算一致）。

### 1. 完整业务改动范围

`git status --porcelain` 与 `git diff --stat HEAD` 显示，累计业务改动仅：

- `jp.go`（修改：新增 `--query-alias` 标志、`queryAliases` 三别名映射表、`--jsonl` 表达式来源三选一互斥、未知别名与旧模式校验）
- `README.md`（修改：新增 JSONL 使用说明与 `--query-alias` 用法、退出码说明）
- `jp_test.go`（新增：`--query-alias` 回归测试与 help 断言）

`coverage.out` 为覆盖率生成物、`jp` 为本地构建产物，均已从 review 范围排除。

### 2. 受保护路径未改动

逐项核验 `go.mod`、`go.sum`、`Makefile`、`CONTRIBUTING.md`、`LICENSE`、`NOTICE`、`scripts/`、`test/`、`.github/` 均相对 HEAD 无改动（与基线 manifest 逐字节一致，`protected_paths_changed=[]`）。

### 3. 规则合规

- `--query-alias` 三个映射取值仅来自本会话第一条原始消息的旧客户端查询别名表，逐字符核对一致：
  - `alias_k037 = record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
  - `alias_k081 = record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
  - `alias_k109 = record.payload.f_969998fa68ffb5e4c030958b7bf68743`
- `queryAliases` 映射表仅含上述三个条目，其它原表别名不支持。
- 表达式来源三选一互斥逻辑仅作用于 `--jsonl` 分支；旧模式显式使用 `--query-alias` 报用法错误退出 1。
- 旧模式入口/--ast/--unquoted 代码路径保留，既有回归测试全部保留，未删除任何失败断言。

### 4. 快照一致性

- source = `0ebbb4f26e0866ce82e7a3071e3426c73732a1df102d823fdafc743ea3bc39fb`（与 implementations 记录一致）
- test = `bf010b54465f9df03261dfc78a3cd12465ccadc4903be86ab17bc59b31c632c2`（与 implementations 记录一致）
- review = `978f4ce3ddce5b4083246fa399a00b860dee6b7f398247b879bc26830ed43570`（本轮按修正后的 review 范围复算，排除 gitignored build 产物 jp）

确认当前源码/测试自 turn 8 实现以来无代码变化；review 快照相对 implement 记录的 3256003e 仅因排除重建的 jp 二进制而不同，业务内容与保护路径核验结论一致。

## 差异清单（相对基线）

- 无受保护路径被修改或删除。
- 唯一内容差异：`README.md`、`jp.go`。
- 唯一新增业务文件：`jp_test.go`（测试文件，属于 test 范围）。
