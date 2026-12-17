# rule_review 报告（attempt 0002）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`jp-jsonl-mode`，含 `--on-error` 增量）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 结论：**passed**（本轮任务范围内对含 `--on-error` 当前代码的规则 review 全部通过）

## 快照

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b` |
| review_snapshot | `197b6c261724b58105e5c5d28dd09ab59c7f6051c0f0e188d130a33b029cfb1d` |
| source_snapshot | `f9cd39bbeae09ebbc1fe9c8fe7339943562c3e63955a4bf14992df0214315659` |
| 生成时间（本节点） | `2026-12-05T13:03:51Z` |

三组快照均使用 `dev_sim snapshot --json` 按 `artifacts/dev-flow/worktree/scope.json` 的范围实时计算（source `f9cd39…`、test `d5353f…`、review `197b6c…`），与 `implementation.json` / `implementations/source.json` 记录的当前实现 ID 一致（代码自 implement 后未变化）。

## 范围核对（CON-01 / 允许目录）

`git status --short` 与 review manifest 比对基线 manifest 后，业务改动仅涉及：

1. `jp.go`（修改）
2. `jp_test.go`（新增）
3. `test/cases/jsonl.bats`（新增）

其余未跟踪项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`coverage.out`、`jp`）均为工具链、产物或生成物，属 review 范围排除项（`scope.json` review.exclude），不是业务变更。未发现对受保护路径、依赖锁、构建脚本（`Makefile`、`go.mod`、`go.sum`）或其它业务文件的改动。

## 基线差异核对

review manifest（entry_count 41 → 43）较基线的差异为：

- `jp.go`：内容变化（`dd352bdd…` → `3b678b7d…`）
- `jp_test.go`：新增
- `test/cases/jsonl.bats`：新增

其余 40 个文件 sha256 均与基线一致（含 `test/cases/search.bats`、`test/compliance/*`、`Makefile`、`go.mod`、`go.sum`），无删除、无改名、无越界新增。

## 旧模式行为不变（REQ-11 / CON-02）

`git diff jp.go` 显示：旧逻辑主体被原样搬迁为 `runJSON`（`getExpression` 抽取不改语义），`--ast` 分支先于 `--jsonl` 判定，退出码 0/1/2/3 保持不变；`--jsonl` 仅在 `runMain` 中新增一个分流分支。既有 `test/cases/search.bats`（11 项）与 JMESPath compliance 全部通过（见 unit_test 阶段 `make test` 结果：26 bats 全过 + compliance OK）。

## 禁止项 / alias_k*（REQ-14 / CON-03）

`grep -rn 'alias_k' jp.go jp_test.go test/` → **no matches**。代码与测试无 alias_k* 引用。

## 逐项规则结论

- 允许目录：通过（仅 `jp.go`、`jp_test.go`、`test/cases/jsonl.bats`）
- 禁止文件/受保护路径：通过（无改动）
- 旧模式不变：通过（纯搬迁 + 单一分流；search.bats + compliance 全过）
- 无 alias_k*：通过
- 一次编译 / 流式 / `--on-error` 语义与退出码：代码结构符合计划（详见 `unit-test/attempts/0002/report.md` 与 Go 单测）
