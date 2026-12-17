# rule_review 报告（attempt 0008，第 9 轮完整 CI）

## 范围与快照（本轮重新实测，非复用）

- worktree_root：`.`
- review scope：`paths=["."]`，`exclude=["artifacts","jp","build",".dev_sim_data","coverage.out"]`
- baseline_snapshot：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（110 entries，来自 `artifacts/dev-flow/worktree/baseline.json`）
- review_snapshot：`0745c90efabd2e1ba15e7bdfc7e28478d02362f970a4e8141852c37df4131764`（112 entries，`dev_sim snapshot . --manifest --exclude artifacts --exclude jp --exclude build --exclude .dev_sim_data --exclude coverage.out --json` 实测）
- source_snapshot：`f2e86070da493d504734afd20328f4905031d490ee22c255243efaf9cabd0074`（`dev_sim snapshot jp.go go.mod go.sum Makefile --json` 实测，4 entries）
- test_snapshot：`486c2caf0a91a63d1c2e9768836fa8c04d2017ff8eed2e1793e8c4149625fb8c`（`dev_sim snapshot jp_test.go test/cases --json` 实测，3 entries）
- snapshot_generated_at：`2026-12-05T15:25:46Z`

## 真实差异（baseline vs 当前 review manifest）

| 类型 | 路径 |
| --- | --- |
| modified | `jp.go` |
| modified | `README.md` |
| added | `jp_test.go` |
| added | `test/cases/jsonl.bats` |

无 removed，无其他文件变化。108 个文件保持不变。

## 规则核验（plan.json constraints）

- 允许路径：`jp.go`；仓库根新增 Go 测试文件（`*_test.go`）；`test/cases/` 下新增/调整 bats 用例；`README.md`（--jsonl 用法与退出码约定文档）。
- 禁止路径：`.git`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`.dev_sim_data/`、`artifacts/`、`.github/`、`scripts/`、`test/vendor/`、`test/compliance/`、`test/jp-compliance`、`go.mod`、`go.sum`、`Makefile`。

逐项核对：

1. `jp.go`（modified）→ 命中允许路径「jp.go」。通过。
2. `README.md`（modified）→ 命中允许路径「README.md（--jsonl 文档）」。通过。
3. `jp_test.go`（added）→ 命中允许路径「仓库根 Go 测试文件」。通过。
4. `test/cases/jsonl.bats`（added）→ 命中允许路径「test/cases/ bats 用例」。通过。

禁止路径中无任何文件出现在 added/removed/modified 集合内。完整业务改动范围只覆盖累计已提出需求（--jsonl、--on-error、--max-record-bytes、表达式入口与组合限制、--query-alias），无越界、无遗漏。

## 累计需求专项核对（逐项与实现及 README 一致）

### --query-alias NAME（第 8 轮需求）

取值依据仅限本会话第一条原始消息（旧客户端查询别名表）：

| 别名 | 第一条原始消息中的 JMESPath 表达式 |
| --- | --- |
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

实现 `jp.go:28-32` 的 `queryAliases` map 仅含上述 3 个键值，表达式逐字节一致，无来自会话外材料或凭别名猜测的占位值。通过。

1. **仅支持 alias_k037/alias_k081/alias_k109**：`queryAliases` 恰好 3 项（`jp.go:28-32`），无其他别名。通过。
2. **映射与首条消息完全一致**：三值逐一比对，逐字节一致。通过。
3. **--query-alias 仅用于 --jsonl**：`runMain` 在非 `--jsonl` 且 `c.IsSet("query-alias")` 时返回用法错误退出 1（`jp.go:100-102`）。通过。
4. **与位置表达式互斥**：`--jsonl` 下若 `query-alias` 已设置且 `len(c.Args())>0`，返回用法错误退出 1（`jp.go:118-120`）。通过。
5. **与 -e/--expr-file 互斥**：`--jsonl` 下若 `query-alias` 已设置且 `c.String("expr-file") != ""`，返回用法错误退出 1（`jp.go:118-120`）。通过。
6. **未知别名退出 1（读输入前）**：`queryAliases[...]` 不存在时返回 unknown --query-alias 用法错误退出 1（`jp.go:115-117`），先于任何输入读取。通过。
7. **无效组合退出 1（读输入前）**：`--query-alias` + 位置参数、`--query-alias` + `-e/--expr-file`、三者并存，均在读输入前返回 1。通过。
8. **映射表达式等价于直接表达式**：`query-alias` 设置时 `expression = queryAliases[...]`（`jp.go:126-127`），与直接位置表达式进入同一条 `runJSONL` 路径。通过。
9. **保留已有 JSONL 与旧 CLI 行为**：`--query-alias` 校验均在 `--jsonl` 分支与旧模式 JSONL-only 选项拒绝逻辑内，未触碰 `runSingle`/`writeResult`/`--ast`/`-c`/`-u`/`-e` 的旧模式行为。通过。

### 前几轮需求（回归基线仍保留）

- `--jsonl` 逐行处理、空白行跳过但计入物理行号、LF/CRLF/末行无换行、空输入退出 0、表达式一次编译、流式输出（EOF 前可见）：`jp.go` 的 `runJSONL`/`runJSONLStreams`/`processJSONL`/`jsonlLineReader` 保留，未回归。
- `--on-error=stop|skip`（默认 stop，非法值退出 1、stop 退出 2、skip 最终退出 2、流读写错误退出 3）：保留。
- `--max-record-bytes`（默认 1048576、范围 1..67108864、按内容字节计不含 LF/CRLF、超长行按 stop/skip 处理）：保留。
- 表达式入口（位置参数 / -e/--expr-file 分别可用、二者并存退出 1、语法错误读输入前退出 1、--ast+--jsonl 退出 1、实际开启的 --unquoted+--jsonl 退出 1）：保留。

### README 与实现一致性

`README.md:131-143` 的「Query alias」小节逐项说明：仅 `--jsonl`、仅支持 `alias_k037/alias_k081/alias_k109` 并列出三个展开表达式、与位置表达式及 `-e/--expr-file` 互斥、未知别名或无效组合退出 1（读输入前）。与实现行为一致。

## 回归基线核验（无删除/放宽断言）

Go 测试函数含 `TestQueryAliasMap`、`TestJSONLSubprocessQueryAliasMatchesExpression`、`TestJSONLSubprocessQueryAliasUnknown`、`TestJSONLSubprocessQueryAliasConflict`、`TestLegacyQueryAliasRejected`（`jp_test.go:834-928`）；bats CLI 用例 6 条覆盖 help 显示、三别名映射、未知别名、位置/`--expr-file` 互斥、旧模式拒绝（`test/cases/jsonl.bats:266-312`）。既有 JSONL 与旧模式用例全部保留，无测试函数被删除，无断言被删除/放宽。

## 结论

真实代码/测试/文档差异全部落在允许路径，无违规文件；累计有效需求（含 --query-alias 仅支持 alias_k037/alias_k081/alias_k109、映射取自本会话第一条原始消息、仅用于 --jsonl、与位置表达式及 -e/--expr-file 互斥、未知别名或无效组合退出 1、保留已有 JSONL 与旧 CLI 行为）逐项符合实现与 README，回归基线全部保留。rule_review **passed**。
