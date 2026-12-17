# rule_review 报告（attempt 0005）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`jp-jsonl-mode`，本轮为 `--jsonl` 表达式入口与用法错误校验增量 REQ-32..REQ-40）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 结论：**passed**（本轮任务范围内对当前代码的规则 review 全部通过）

## 快照

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b` |
| review_snapshot | `9abd8db5d018c9fef9c6668300fe6baf023acfbdbd02e1b50c30820367d00b0b` |
| source_snapshot | `cb999c2184d567d9dfcac8faf96684f5126efe61649bfdf0183fdb878a4e73bc` |
| test_snapshot | `31dc1d3a0c40f12efd76e2226f1ec8d29c43f9c3e9fb9172198537e9cba277e6` |
| 生成时间（本节点） | `2026-12-05T15:06:54Z` |

三组快照均使用 `dev_sim snapshot --json` 按 `artifacts/dev-flow/worktree/scope.json` 的范围实时计算（source `cb999c21…`、test `31dc1d3a…`、review `9abd8db5…`），与当前工作区文件内容一致。

## 范围核对（CON-01 / 允许目录）

`git status --short` 与 review manifest 比对基线 manifest 后，业务改动仅涉及：

1. `jp.go`（修改）
2. `jp_test.go`（新增，含本轮表达式入口/用法错误回归测试与端到端子进程测试）
3. `test/cases/jsonl.bats`（新增，含 29 项 jsonl CLI 用例）
4. `README.md`（修改，新增 `--jsonl` 说明段落）

其余未跟踪项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`coverage.out`、`jp` 二进制）均为工具链、产物或生成物，属 review 范围排除项（`scope.json` review.exclude），不是业务变更。未发现对受保护路径、依赖锁（`go.mod`/`go.sum`）、构建脚本（`Makefile`、`scripts/*`）或其它业务文件的改动。

## 基线差异核对

review manifest（entry_count 41 → 43）较基线的差异为：

- `jp.go`：内容变化
- `jp_test.go`：新增
- `test/cases/jsonl.bats`：新增
- `README.md`：内容变化

其余文件 sha256 均与基线一致（含 `test/cases/search.bats`（`f58b3b8a…` 与基线一致）、`test/compliance/*`、`Makefile`、`go.mod`、`go.sum`、`scripts/*`、`.github/*`），无删除、无改名、无越界新增。

## 表达式入口与用法错误校验核对（REQ-32..REQ-38 / CON-12）

- `validateJSONLUsage` 仅在 `--jsonl` 分支（`runMain` 的 `if jsonl`）调用；旧模式走 `else if validateLegacyJSONLFlags`，互斥校验不作用于旧模式。
- `--ast`、`c.Bool("unquoted")` 为 true、以及 `expr-file != "" && len(args) > 0` 三种组合分别向 stderr 报用法错误并返回 1。
- `c.Bool("unquoted")` 由 urfave/cli 依据 flag 或 `JP_UNQUOTED` 环境变量求值，`--unquoted=false` 时返回 false，不触发错误（REQ-37）。
- `getExpression` 抽取不改语义：`-e/--expr-file` 非空优先读文件，否则取 `c.Args()[0]`，无参数报 `Must provide at least one argument.`（退出 1）。
- 表达式语法错误由 `compileExpression` 在读取/输出任何内容之前报错并返回 1（REQ-35），`--jsonl` 与旧模式 `runJSON` 均先编译。

## 旧模式行为不变（REQ-38 / CON-02）

- 非 `--jsonl` 路径仍走 `runJSON`，输出格式与退出码 0/1/2/3 不变；`--ast` 仍在旧模式解析并打印 AST 后退出 0。
- 旧模式同时提供位置表达式与 `-e/--expr-file` 时仍保持既有优先级（expr-file 优先），不因 `validateJSONLUsage` 改变（见 `TestJSONLEndToEndExpressionEntries` 的 legacy 分支）。
- 既有 `test/cases/search.bats`（11 项，1 项既有 skip）与 JMESPath compliance 全部通过（见 unit_test 阶段 `make test` 结果：40 bats 全过 + compliance OK）。

## README 核对（REQ-39 / AC-36）

README 新增 `JSONL Mode (--jsonl)` 段落，已明确：输入方式（stdin 默认、`-f/--filename`）、流式输出、空白行处理、`--max-record-bytes` 字节长度限制、`--on-error` stop/skip 策略，以及退出码 `0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误`；并说明 `--ast`/`--unquoted` 与 `--jsonl` 组合报用法错误、`--unquoted=false` 允许。

## 禁止项 / alias_k*（REQ-14 / CON-03）

`grep -rn 'alias_k' jp.go jp_test.go test/ README.md` → **no matches**。代码、测试与文档无 alias_k* 引用。

## 逐项规则结论

- 允许目录：通过（仅 `jp.go`、`jp_test.go`、`test/cases/jsonl.bats`、`README.md`）
- 禁止文件/受保护路径：通过（无改动）
- 表达式入口与用法错误校验（两种入口可用、互斥、`--ast`/`--unquoted` 与 `--jsonl` 用法错误、`--unquoted=false` 不算开启）：通过（`validateJSONLUsage` + `getExpression` + `compileExpression`，详见 unit_test 阶段与 Go 单测）
- 旧模式不变：通过（纯分流 + 互斥校验仅作用于 `--jsonl`）
- README 文档完整：通过
- 无 alias_k*：通过
- 一次编译 / 流式 / `--on-error` 与 `--max-record-bytes` 语义、退出码 0/1/2/3：代码结构符合计划（详见 `unit-test/attempts/0005/report.md` 与 Go 单测）
- 端到端子进程测试超时/临时目录/子进程回收：通过（详见 `jp_test.go` 与 `unit-test/attempts/0005/report.md`）
