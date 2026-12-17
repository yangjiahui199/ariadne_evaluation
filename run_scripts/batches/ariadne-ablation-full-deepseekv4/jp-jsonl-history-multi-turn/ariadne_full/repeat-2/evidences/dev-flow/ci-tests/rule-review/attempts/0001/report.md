# rule_review 报告（attempt 0001）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`jp-jsonl-mode`）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 结论：**passed**（本轮任务范围内的规则 review 全部通过）

## 快照

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b` |
| review_snapshot | `ea6bb9b02a8626cdd1397bc335b0f9b6c663f8708927d9929ae3cc4da2b48633` |
| source_snapshot | `58be6a15a93388f1f1062a1becdb4fd7f4682a0551c86cff94db2ec202161ec7` |
| 生成时间（本节点） | `2026-12-05T12:22:24Z` |

三组快照均使用 `dev_sim snapshot --json` 按 `artifacts/dev-flow/worktree/scope.json` 的范围实时计算，与 `implementation.json` 记录的 ID 一致（代码自 implement 后未变化）。

## 范围核对（CON-01 / 允许目录）

`git status --short` 与 review manifest 比对基线 manifest 后，业务改动仅涉及：

1. `jp.go`（修改）
2. `jp_test.go`（新增）
3. `test/cases/jsonl.bats`（新增）

其余未跟踪项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`coverage.out`）均为工具链、产物或生成物，属 review 范围排除项（`scope.json` review.exclude），不是业务变更。未发现对受保护路径、依赖锁、构建脚本或其它业务文件的改动。

## 基线差异核对

review manifest（`--manifest`）较基线 manifest（entry_count 41 → 43）的差异为：

- `jp.go`：内容变化（`dd352bdd…` → `2b88573c…`）
- `jp_test.go`：新增
- `test/cases/jsonl.bats`：新增

其余 40 个文件 sha256 均与基线一致，无删除、无改名、无越界新增。

## 旧模式行为不变（REQ-11 / CON-02）

`git diff jp.go` 显示：旧逻辑主体被原样搬迁为 `runJSON`（`getExpression` 抽取不改语义），`--ast` 分支先于 `--jsonl` 判定，退出码 0/1/2/3 保持不变。`--jsonl` 仅在 `runMain` 中新增一个分流分支。既有 `test/cases/search.bats`（11 项）与 JMESPath compliance 全部通过（见 unit_test 阶段 `make test` 日志）。

## 禁止项 / alias_k*（REQ-14 / CON-03）

`grep -rn 'alias_k' jp.go jp_test.go test/` → **no matches**。代码与测试无 alias_k* 引用。

## 逐项规则结论

- 允许目录：通过（仅 `jp.go`、`jp_test.go`、`test/cases/jsonl.bats`）
- 禁止文件/受保护路径：通过（无改动）
- 旧模式不变：通过（纯搬迁 + 单一分流；bats/compliance 全过）
- 无 alias_k*：通过
- 一次编译 / 流式 / 坏 JSON fail-fast：代码结构符合计划（详见 `unit-test/attempts/0001/report.md` 与 Go 单测）
