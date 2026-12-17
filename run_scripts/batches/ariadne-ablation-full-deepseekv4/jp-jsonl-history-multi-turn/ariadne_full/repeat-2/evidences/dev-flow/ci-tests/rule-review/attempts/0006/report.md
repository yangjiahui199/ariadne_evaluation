# rule_review 报告（attempt 0006 · --query-alias 别名表达式入口）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`jp-jsonl-mode`，本轮为 `--query-alias` 增量 REQ-41..REQ-47）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 结论：**passed**（本轮任务范围内对当前代码的规则 review 全部通过）

## 快照

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b` |
| review_snapshot | `b7b17c65408367cb5acec1293b5a01eb2e0769f00cd060c6d69d7285cd91b69d` |
| source_snapshot | `6e41edd81b5a7f37830969b5ed031b636b091d6b44aabeb592e60d55c458c4f9` |
| test_snapshot | `7695a8e0f2c16a173b0d292defa0c06187d66861ef2ef0750b58fd43b411a072` |
| 生成时间（本节点） | `2026-12-05T16:03:11Z` |

三组快照均使用 `dev_sim snapshot --json` 按 `artifacts/dev-flow/worktree/scope.json` 的范围实时计算（source `6e41edd8…`、test `7695a8e0…`、review `b7b17c65…`），与当前工作区文件内容及 `implementation.json` 的 snapshot 一致。

## 范围核对（CON-01 / 允许目录）

`git status --short` 与 review manifest 比对基线 manifest（`artifacts/dev-flow/worktree/baseline.json`，entry_count 41）后，业务改动仅涉及：

1. `jp.go`（修改，sha256 `dd352bdd…` → `cbc10b31…`）
2. `jp_test.go`（新增）
3. `test/cases/jsonl.bats`（新增）
4. `README.md`（修改，sha256 `2e01ed60…` → `55e389b3…`）

其余未跟踪项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`coverage.out`、`jp` 二进制）均为工具链、产物或生成物，属 review 范围排除项（`scope.json` review.exclude），不是业务变更。未发现对受保护路径、依赖锁（`go.mod`/`go.sum`）、构建脚本（`Makefile`、`scripts/*`）或其它业务文件的改动。

## 基线差异核对

review manifest（entry_count 41 → 43）较基线的差异为：

- `jp.go`：内容变化
- `jp_test.go`：新增
- `test/cases/jsonl.bats`：新增
- `README.md`：内容变化

其余文件 sha256 均与基线一致（含 `test/cases/search.bats`（`f58b3b8a…`）、`test/compliance/*`、`Makefile`、`go.mod`、`go.sum`、`scripts/*`、`.github/*`），无删除、无改名、无越界新增。

## 三个别名映射逐字符核对（REQ-42 / CON-13）

取值依据**仅限本会话第一条原始消息**（turns.jsonl seq 1）。逐字符比对 `jp.go:30-34` 的 `queryAliases`：

| 别名 | 第一条原始消息 | 实现（`jp.go`） | 一致 |
| --- | --- | --- | --- |
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | ✓ |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | ✓ |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | ✓ |

三个映射与原表完全一致，未凭别名猜值、未从会话外材料取值；`resolveQueryAlias`（`jp.go:175-182`）仅按 `queryAliases` 查找，不构造/拼接表达式。

## 仅 --jsonl 生效（REQ-41 / CON-13）

- `runMain`（`jp.go:204-212`）：`--jsonl` 分支走 `validateJSONLUsage`，非 `--jsonl` 分支走 `validateLegacyJSONLFlags`。
- `validateLegacyJSONLFlags`（`jp.go:116-127`）用 `c.IsSet("query-alias")` 检测旧模式显式传入 `--query-alias`，报 `--query-alias is only valid with --jsonl` 并退出 1，与 `--on-error`/`--max-record-bytes` 一致。
- `getExpression`（`jp.go:184-202`）仅在 `--jsonl` 校验通过后解析别名；旧模式不读取 `query-alias`。

## 与位置表达式及 -e/--expr-file 互斥（REQ-43 / CON-13）

`validateJSONLUsage`（`jp.go:148-170`）：

- `hasPos := len(c.Args()) > 0`、`hasExprFile := c.String("expr-file") != ""`、`hasQueryAlias := c.IsSet("query-alias")`。
- `hasQueryAlias && (hasPos || hasExprFile)` 报 `Cannot combine --query-alias with a positional expression or --expr-file with --jsonl` 并退出 1。
- 仅作用于 `--jsonl` 分支，旧模式保持既有 `expr-file` 优先行为不变。

## 未知别名 / 无效组合报用法错误退出 1（REQ-44 / CON-13）

- `resolveQueryAlias`（`jp.go:175-182`）对不在 `queryAliases` 中的名称（含空串与其它 `alias_k*`）报 `Unknown --query-alias …: must be one of alias_k037, alias_k081, alias_k109` 并返回 1。
- 组合校验由 `validateJSONLUsage` 返回 1（含 `--query-alias` + 位置表达式、`--query-alias` + `-e/--expr-file`）。
- 全代码范围内仅 `alias_k037`/`alias_k081`/`alias_k109` 作为受支持别名出现；`alias_k001`/`alias_k038`/`alias_k082` 仅出现在 `jp_test.go` 的「未知别名应拒绝」测试输入中，无任何其它 `alias_k*` 映射（见 meta.json 的 query_alias_mappings 与下方逐项结论）。

## 既有 JSONL 与旧 CLI 不回归（REQ-45 / CON-13）

- `--query-alias` 解析后复用既有 `compileExpression`/`runJSONL` 流程，不复制一套求值逻辑。
- 非 `--jsonl` 路径 `runJSON`、`--ast`、`-u`、`-e` 优先级与基线一致；`--query-alias` 不影响旧模式。
- 完整回归由 unit_test 阶段实测证明：`test/cases/search.bats` 11 项（1 项既有 skip）全过、`test/cases/jsonl.bats` 37 项全过、JMESPath compliance `OK`。

## README 核对（REQ-46 / AC-45）

README 在 `JSONL Mode` 章节新增 `Predefined expressions (--query-alias)` 段落（README.md:133-153）：明确仅用于 `--jsonl`、三个受支持别名及精确映射、与位置表达式/`-e/--expr-file` 互斥、未知别名或无效组合退出 1、旧模式显式传退出 1；退出码 `1` 说明中已含 `--query-alias` 相关用法错误。

## 逐项规则结论

- 允许目录：通过（仅 `jp.go`、`jp_test.go`、`test/cases/jsonl.bats`、`README.md`）
- 禁止文件/受保护路径：通过（无改动）
- 三个别名映射逐字符一致（仅依据第一条原始消息）：通过
- 仅 `--jsonl` 生效、旧模式显式传退出 1：通过（`validateLegacyJSONLFlags` + `getExpression` 分流）
- 与位置表达式/`-e/--expr-file` 互斥：通过（`validateJSONLUsage`）
- 未知别名/无效组合报用法错误退出 1：通过（`resolveQueryAlias` 返回 1，全代码无其它 `alias_k*` 映射）
- 既有 JSONL 与旧 CLI 不回归：通过（详见 unit_test 阶段实测）
- README 文档完整：通过
- 测试覆盖正确映射/未知别名/互斥：通过（`TestResolveQueryAlias`、`TestJSONLEndToEndQueryAlias`、扩展的 `TestValidateJSONLUsage`/`TestValidateLegacyJSONLFlags`、`jsonl.bats` 用例）
