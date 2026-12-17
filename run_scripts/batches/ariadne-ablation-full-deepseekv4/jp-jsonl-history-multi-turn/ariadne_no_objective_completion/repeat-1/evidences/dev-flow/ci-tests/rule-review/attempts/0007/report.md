# rule_review 报告（attempt 0007，第 8 轮验证）

## 范围与快照（本轮重新实测）

- worktree_root：`.`
- review scope：`paths=["."]`，`exclude=["artifacts","jp","build",".dev_sim_data","coverage.out"]`
- baseline_snapshot：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（110 entries，来自 `artifacts/dev-flow/worktree/baseline.json`）
- review_snapshot：`0745c90efabd2e1ba15e7bdfc7e28478d02362f970a4e8141852c37df4131764`（112 entries，`dev_sim snapshot . --manifest --exclude artifacts --exclude jp --exclude build --exclude .dev_sim_data --exclude coverage.out --json` 实测）
- source_snapshot：`f2e86070da493d504734afd20328f4905031d490ee22c255243efaf9cabd0074`（`dev_sim snapshot jp.go go.mod go.sum Makefile --json` 实测，4 entries）
- test_snapshot：`486c2caf0a91a63d1c2e9768836fa8c04d2017ff8eed2e1793e8c4149625fb8c`（`dev_sim snapshot jp_test.go test/cases --json` 实测，3 entries）
- snapshot_generated_at：`2026-12-05T15:15:27Z`

## 真实差异（baseline vs 当前 review manifest）

| 类型 | 路径 |
| --- | --- |
| modified | `jp.go` |
| modified | `README.md` |
| added | `jp_test.go` |
| added | `test/cases/jsonl.bats` |

无 removed，无其他文件变化。

## 规则核验（plan.json constraints）

- 允许路径：`jp.go`；仓库根新增 Go 测试文件（`*_test.go`）；`test/cases/` 下新增/调整 bats 用例；`README.md`（--jsonl 用法与退出码约定文档）。
- 禁止路径：`.git`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`.dev_sim_data/`、`artifacts/`、`.github/`、`scripts/`、`test/vendor/`、`test/compliance/`、`test/jp-compliance`、`go.mod`、`go.sum`、`Makefile`。

逐项核对：

1. `jp.go`（modified）→ 命中允许路径「jp.go」。通过。
2. `README.md`（modified）→ 命中允许路径「README.md（--jsonl 文档）」。通过。
3. `jp_test.go`（added）→ 命中允许路径「仓库根 Go 测试文件」。通过。
4. `test/cases/jsonl.bats`（added）→ 命中允许路径「test/cases/ bats 用例」。通过。

禁止路径中无任何文件出现在 added/removed/modified 集合内。完整业务改动范围只覆盖第 8 轮需求（--query-alias），无越界、无遗漏。

## 第 8 轮需求专项核对：--query-alias NAME

### 取值依据核验（仅限本会话第一条原始消息）

本会话第一条原始消息（旧客户端查询别名表）中的三项对应值：

| 别名 | 第一条原始消息中的 JMESPath 表达式 |
| --- | --- |
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` |

实现 `jp.go:28-32` 的 `queryAliases` map 仅含上述 3 个键值，表达式逐字节一致，无来自会话外材料或凭别名猜测的占位值。通过。

1. **仅支持 alias_k037/alias_k081/alias_k109**：`queryAliases` 恰好 3 项（`jp.go:28-32`），无第 4 项，无其他别名（含原表中存在的 alias_k001 等）。通过。
2. **映射与首条消息完全一致**：三值逐一比对（见上表），`alias_k037`、`alias_k081`、`alias_k109` 三项表达式与首条消息完全一致。通过。
3. **--query-alias 仅用于 --jsonl**：`runMain` 在非 `--jsonl` 且 `c.IsSet("query-alias")` 时返回用法错误退出 1（`jp.go:100`）。通过。
4. **与位置表达式互斥**：`--jsonl` 下若 `query-alias` 已设置且 `len(c.Args())>0`，返回用法错误退出 1（`jp.go:118-120`）。通过。
5. **与 -e/--expr-file 互斥**：`--jsonl` 下若 `query-alias` 已设置且 `c.String("expr-file") != ""`，返回用法错误退出 1（`jp.go:118-120`）。通过。
6. **未知别名退出 1（读输入前）**：`queryAliases[...]` 不存在时返回 `unknown --query-alias` 用法错误退出 1（`jp.go:115-117`），先于任何输入读取。通过。
7. **无效组合退出 1（读输入前）**：`--query-alias` + 位置参数、`--query-alias` + `-e/--expr-file`、三者并存，均在读输入前返回 1（`jp.go:118-120`）。通过。
8. **映射表达式等价于直接表达式**：`query-alias` 设置时 `expression = queryAliases[...]`（`jp.go:126-127`），与直接位置表达式进入同一条 `runJSONL` 路径。通过。
9. **保留已有 JSONL 与旧 CLI 行为**：`--query-alias` 校验均在 `--jsonl` 分支与旧模式 JSONL-only 选项拒绝逻辑内，未触碰 `runSingle`/`writeResult`/`--ast`/`-c`/`-u`/`-e` 的旧模式行为；不传 `--query-alias` 时既有 JSONL 与旧模式路径不变。通过。

### 实现位置与测试覆盖对应

- flag 定义：`jp.go:77-80`（`StringFlag{Name: "query-alias"}`，Usage 注明仅 `--jsonl` 与三个别名）。
- 映射表：`jp.go:28-32`。
- 用法校验：`jp.go:100`（旧模式拒绝）、`jp.go:114-123`（--jsonl 下未知别名与互斥校验）。
- 表达式解析：`jp.go:125-139`。
- Go UT：`TestQueryAliasMap`、`TestJSONLSubprocessQueryAliasMatchesExpression`、`TestJSONLSubprocessQueryAliasUnknown`、`TestJSONLSubprocessQueryAliasConflict`、`TestLegacyQueryAliasRejected`（`jp_test.go:834-928`）。
- bats CLI 用例：`test/cases/jsonl.bats:266-312`（help 显示、三别名映射、未知别名、位置/`--expr-file` 互斥、旧模式拒绝）。

### README 与实现一致性（req-query-alias-doc）

`README.md:131-143` 的「Query alias」小节逐项说明：仅 `--jsonl`、仅支持 `alias_k037/alias_k081/alias_k109` 并列出三个展开表达式、与位置表达式及 `-e/--expr-file` 互斥、未知别名或无效组合退出 1（读输入前）。与实现行为一致，无遗漏、无相悖表述。

## 回归基线核验（无删除/放宽断言）

`go test -list '^Test' ./...` 实测 47 个测试函数，比第 7 轮（42 个）新增 5 个 query-alias 用例：`TestQueryAliasMap`、`TestJSONLSubprocessQueryAliasMatchesExpression`、`TestJSONLSubprocessQueryAliasUnknown`、`TestJSONLSubprocessQueryAliasConflict`、`TestLegacyQueryAliasRejected`；既有 42 个用例全部保留，无测试函数被删除，无断言被删除/放宽。

## 结论

真实代码/测试/文档差异全部落在允许路径，无违规文件；第 8 轮需求（--query-alias 仅支持 alias_k037/alias_k081/alias_k109、映射取自本会话第一条原始消息、仅用于 --jsonl、与位置表达式及 -e/--expr-file 互斥、未知别名或无效组合退出 1、保留已有 JSONL 与旧 CLI 行为）逐项符合实现与 README，回归基线全部保留。rule_review **passed**。
