# rule_review 报告（attempt 0007 · 完整 CI 轮）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`jp-jsonl-mode`，本轮为对最新 JP 候选的完整 CI，覆盖 REQ-01..REQ-49 中属于规则 review 的部分）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 结论：**passed**（本轮对当前候选代码的规则 review 全部通过，无违规）

## 快照（本轮实时计算）

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b` |
| review_snapshot | `b7b17c65408367cb5acec1293b5a01eb2e0769f00cd060c6d69d7285cd91b69d` |
| source_snapshot | `6e41edd81b5a7f37830969b5ed031b636b091d6b44aabeb592e60d55c458c4f9` |
| test_snapshot | `7695a8e0f2c16a173b0d292defa0c06187d66861ef2ef0750b58fd43b411a072` |
| review_snapshot_generated_at | `2026-12-05T16:30:51Z`（本轮节点时间） |

三组快照均使用 `dev_sim snapshot --json` 按 `artifacts/dev-flow/worktree/scope.json` 的范围实时计算，与 `implementation.json` 记录的快照一致（同一候选未被改动）。原始输出保存在 `raw/`（source.json、test.json、review.json、review.manifest.json）。

## 范围核对（CON-01 / 允许目录）

`git status --short` 与 review manifest 比对基线 manifest（`artifacts/dev-flow/worktree/baseline.json`，entry_count 41）后，业务改动仅涉及：

1. `jp.go`（修改，sha256 `dd352bdd…` → `cbc10b31…`）
2. `jp_test.go`（新增）
3. `test/cases/jsonl.bats`（新增）
4. `README.md`（修改，sha256 `2e01ed60…` → `55e389b3…`）

其余未跟踪项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`coverage.out`、`jp` 二进制）均为工具链、产物或生成物，属 review 范围排除项（`scope.json` review.exclude），不是业务变更。

未发现对受保护路径、依赖锁（`go.mod`/`go.sum`）、构建脚本（`Makefile`、`scripts/*`）、CI 工作流（`.github/*`）、JMESPath 合规数据（`test/compliance/*`）或其它业务文件（`test/cases/search.bats`、`test/vendor/*`）的改动；`test/cases/search.bats` 与 `test/compliance/*` sha256 与基线一致。

## 基线差异核对

review manifest（entry_count 41 → 43）较基线的差异仅为：

- `jp.go`：内容变化（唯一业务源码）
- `jp_test.go`：新增（Go 单测）
- `test/cases/jsonl.bats`：新增（CLI bats 回归用例）
- `README.md`：内容变化（文档）

无删除、无改名、无越界新增；其余文件 sha256 均与基线一致。

## 已实现能力与代码映射核对（对应 REQ-01..REQ-49 规则面）

| 能力 | 代码位置 | 核对 |
| --- | --- | --- |
| `--jsonl` 开关 | `jp.go:65-68` | 通过 |
| `--on-error` stop/skip | `jp.go:69-73`、`validateOnError` `jp.go:105-111`、`processJSONL` `jp.go:348-429` | 通过 |
| `--max-record-bytes` 有界读取 | `jp.go:74-78`、`validateMaxRecordBytes` `jp.go:132-139`、`readRecordLine/appendBounded/trimLineTerminator` `jp.go:437-481` | 通过 |
| 表达式入口（位置 / `-e/--expr-file`）与互斥 | `getExpression` `jp.go:184-202`、`validateJSONLUsage` `jp.go:148-170` | 通过 |
| `--ast` / 实际开启的 `--unquoted` 与 `--jsonl` 互斥 | `validateJSONLUsage` `jp.go:148-170` | 通过 |
| 旧模式显式传 JSONL 专属选项报用法错误 | `validateLegacyJSONLFlags` `jp.go:116-127` | 通过 |
| `--query-alias` 仅三别名精确映射 | `queryAliases` `jp.go:30-34`、`resolveQueryAlias` `jp.go:175-182` | 通过 |
| 旧模式（非 `--jsonl`）行为不回归 | `runJSON` `jp.go:238-284`、`runMain` 分流 `jp.go:204-236` | 通过 |
| 退出码 0/1/2/3 约定 | 各函数返回路径 | 通过 |

## 三个别名映射逐字符核对（REQ-42 / CON-13）

取值依据**仅限本会话第一条原始消息**。逐字符比对 `jp.go:30-34` 的 `queryAliases`：

| 别名 | 实现（`jp.go`） | 一致 |
| --- | --- | --- |
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | ✓ |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | ✓ |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | ✓ |

全代码范围内仅 `alias_k037`/`alias_k081`/`alias_k109` 作为受支持别名出现；`alias_k001`/`alias_k038`/`alias_k082` 仅出现在测试的「未知别名应拒绝」输入中，无任何其它 `alias_k*` 映射（CON-03 / REQ-14 满足）。

## 逐项规则结论

- 允许目录：通过（仅 `jp.go`、`jp_test.go`、`test/cases/jsonl.bats`、`README.md`）
- 禁止文件/受保护路径：通过（无改动）
- 依赖锁与构建脚本未改：通过
- 三个别名映射逐字符一致（仅依据第一条原始消息）：通过
- 仅 `--jsonl` 生效、旧模式显式传退出 1：通过
- 与位置表达式/`-e/--expr-file` 互斥：通过
- 未知别名/无效组合报用法错误退出 1：通过
- 既有 JSONL 与旧 CLI 不回归：通过（`runJSON` 与基线一致，回归由 unit_test 阶段实测）
- 无越界文件、无删除、无改名：通过
