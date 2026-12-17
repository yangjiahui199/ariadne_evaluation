# rule_review 报告（attempt 0004）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`jp-jsonl-mode`，含 `--on-error`、`--max-record-bytes` 与端到端子进程回归测试增量 REQ-26..REQ-31）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 结论：**passed**（本轮任务范围内对含端到端子进程回归测试的当前代码的规则 review 全部通过）

## 快照

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b` |
| review_snapshot | `1626f096689add61b255cf0bb9bd011d857efd11682f30d15a813a2843a3e738` |
| source_snapshot | `8ad3b3c4de10d8da62d3e77d817d30eb748e15ca34783633d17f042404b36509` |
| test_snapshot | `64d8267b6132e3e43a67807dd1926c0ff2cdbd291df96a21137d389b624c0618` |
| 生成时间（本节点） | `2026-12-05T14:25:45Z` |

三组快照均使用 `dev_sim snapshot --json` 按 `artifacts/dev-flow/worktree/scope.json` 的范围实时计算，与 `implementation.json` 记录的当前实现 ID 完全一致（source `8ad3b3c4…`、test `64d8267b…`、review `1626f096…`），证明自 implement 完成后源码/测试/审查范围内文件未再变化。

## 范围核对（CON-01 / 允许目录）

`git status --short` 与 review manifest 比对基线 manifest 后，业务改动仅涉及：

1. `jp.go`（修改，当前 `6c9b06c8…`）
2. `jp_test.go`（新增，当前 `a922043c…`，含本轮端到端子进程测试）
3. `test/cases/jsonl.bats`（新增，当前 `ca8f5de7…`）

其余未跟踪项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`coverage.out`、`jp` 二进制）均为工具链、产物或生成物，属 review 范围排除项（`scope.json` review.exclude），不是业务变更。未发现对受保护路径、依赖锁（`go.mod`/`go.sum`）、构建脚本（`Makefile`、`scripts/*`）或其它业务文件的改动。

## 基线差异核对

review manifest（entry_count 41 → 43）较基线的差异为：

- `jp.go`：内容变化（基线 `dd352bdd…` → 当前 `6c9b06c8…`）
- `jp_test.go`：新增（当前 `a922043c…`）
- `test/cases/jsonl.bats`：新增（当前 `ca8f5de7…`）

其余 40 个文件 sha256 均与基线一致（含 `test/cases/search.bats`、`test/compliance/*`、`Makefile`、`go.mod`、`go.sum`、`scripts/*`、`.github/*`），无删除、无改名、无越界新增。

## 旧模式行为不变（REQ-11 / CON-02 / REQ-23）

- 非 `--jsonl` 路径仍走 `runJSON`，与旧实现字节级一致（`getExpression` 抽取不改语义，退出码 0/1/2/3 不变）。
- 旧模式新增 `validateLegacyJSONLFlags`：仅当 `c.IsSet("on-error")` 或 `c.IsSet("max-record-bytes")`（显式传入，含等于默认值）时才报用法错误退出 1；未显式传入时旧模式照常工作。
- 既有 `test/cases/search.bats`（11 项，1 项为既有 skip）与 JMESPath compliance 全部通过（见 unit_test 阶段 `make test` 结果：34 bats 全过 + compliance OK）。

## 禁止项 / alias_k*（REQ-14 / CON-03）

`grep -rn 'alias_k' jp.go jp_test.go test/` → **no matches**。代码与测试无 alias_k* 引用。

## 端到端子进程测试与资源清理核对（REQ-26..REQ-31 / CON-11）

- `buildJP` 用 `go build -o` 在 `t.TempDir` 准备 jp 可执行文件；`startJP` 建立 stdin/stdout 管道与 stderr 捕获并注册 `t.Cleanup` 兜底 Kill；`jpProc.finish` 关闭 stdin、读净 stdout 并 `Wait` 回收；交互读/写与进程退出均带 5s/15s 超时。
- `TestJSONLEndToEndStreamsBeforeStdinClose`：写入首条完整记录后保持 stdin 开启，`readLineWithTimeout` 在 5s 内读得首条完整输出（早于写入第二条记录/关闭 stdin），证明流式输出不依赖关闭 stdin。
- `TestJSONLEndToEndSkipOverlongLineRecovers`：`--jsonl --on-error=skip --max-record-bytes=5` 注入有效行、空白行、8 字节超长行与后续正常行，断言 stdout=`1\n2\n`、stderr 含 `line 3`（空白行计入物理行号）、退出码 2。
- 未删除或弱化任何既有失败断言：`jp_test.go` 与 `test/cases/jsonl.bats` 为新增文件，`test/cases/search.bats` 与 `test/compliance/*` 未改动（sha256 与基线一致），`git diff` 显示 `jp.go` 仅有新增/迁移、无删除断言。

## 逐项规则结论

- 允许目录：通过（仅 `jp.go`、`jp_test.go`、`test/cases/jsonl.bats`）
- 禁止文件/受保护路径：通过（无改动）
- 旧模式不变 + 旧模式用法错误语义：通过（纯搬迁 + 单一分流 + `c.IsSet` 检测）
- 无 alias_k*：通过
- 一次编译 / 流式 / `--on-error` 与 `--max-record-bytes` 语义、退出码 0/1/2/3：代码结构符合计划（详见 `unit-test/attempts/0004/report.md` 与 Go 单测）
- 端到端子进程测试超时/临时目录/子进程回收：通过（详见 `jp_test.go` 与 `unit-test/attempts/0004/report.md`）
