# rule_review 报告（attempts/0007）

## 范围与基线

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan_id `jp-jsonl-basics`，constraints 已含 --query-alias 别名映射条目）
- 共享范围：`artifacts/dev-flow/worktree/scope.json`
  - review：业务根 `.`，排除 `artifacts` / `build` / `jp` / `coverage.out`
  - source：`jp.go`、`go.mod`、`go.sum`
  - test：`test/`、`jp_test.go`
- 基线（改动前 review 快照）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（entry_count=110，generated_at 2026-12-05T12:11:55Z）
- 本轮（turn8）用 `dev_sim snapshot`（CLI 0.2.9）重新计算三组快照：
  - source_snapshot：`b3054e9854a5b92b06e33a63724ed7c9e1730acd322b4fbdc9edffb0232cab54`（entry_count=3）
  - test_snapshot：`36ae7e526fae84acc425cfc7424b3e5c1a94c05cdd6dbb40923cc774c4b63120`（entry_count=25）
  - review_snapshot：`aefb45cc514dc4cc9943d60327fc327334f3de38f320f061c0e24329a0fc2bba`（entry_count=111）
  - 生成时间：2026-12-05T16:00:58Z（三组同一时刻计算）

三组快照较 turn6/turn7 变化，源于本轮新增的 `--query-alias` 业务改动（`jp.go` 的 queryAliases 映射与用法守卫、`README.md` 查询别名章节、`jp_test.go` 的 7 个 query-alias 测试）。

## 三个映射的逐字一致性核验（取值依据仅限本会话第一条原始消息）

用脚本读取 `turns.jsonl` 的 `seq == 1` 第一条原始消息，提取三个别名对应的 `别名=JMESPath` 文本，并与 `jp.go` 的 `queryAliases` 映射逐字比对：

| 别名 | 第一条原始消息取值（原文） | jp.go 实现 | 逐字一致 |
| --- | --- | --- | --- |
| alias_k037 | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | 是 |
| alias_k081 | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | 是 |
| alias_k109 | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | 是 |

脚本比对结果 `ALL MATCH: True`。三个映射严格取自本会话第一条原始消息，未从会话外文案/答案材料取值，未凭别名猜测，未生成占位映射。

## --query-alias 用法守卫核验

`jp.go` `runMain` 实现（`c.IsSet("query-alias")` 分支）：

- 仅用于 `--jsonl`：`!c.Bool("jsonl")` → `--query-alias can only be used with --jsonl`（errMsg 退出 1）
- 与 `-e/--expr-file` 互斥：`c.String("expr-file") != ""` → 退出 1
- 与位置表达式互斥：`len(c.Args()) > 0` → 退出 1
- 未知别名：`queryAliases[alias]` 缺失 → `Unknown --query-alias: %q ...` 退出 1

用真实 `go build` 产物 `/tmp/jp_verify` 实测：

- `--jsonl --query-alias=alias_k037` → 退出 0，输出 `"k037"` ✓
- `--jsonl --query-alias=alias_k081` → 退出 0，输出 `"k081"` ✓
- `--jsonl --query-alias=alias_k109` → 退出 0，输出 `"k109"` ✓
- `--jsonl --query-alias=alias_k001`（旧表存在但不支持）→ 退出 1 ✓
- `--jsonl --query-alias=alias_k110`（旧表存在但不支持）→ 退出 1 ✓
- `--jsonl --query-alias=bogus` → 退出 1 ✓
- `--jsonl --query-alias=alias_k037 foo`（位置表达式）→ 退出 1 ✓
- `--jsonl --query-alias=alias_k037 -e <file>`（expr-file）→ 退出 1 ✓
- `--query-alias=alias_k037`（无 --jsonl 旧模式）→ 退出 1 ✓
- `jp foo` → 退出 0，输出 `"bar"` ✓（旧单文档模式不变）
- `jp --jsonl foo` → 退出 0，输出 `"bar"` ✓（既有 JSONL 不变）

以上全部符合任务要求。

## 完整业务改动范围核验

`git status --short` 与 `git diff --name-only`（tracked）：

- tracked 修改：`README.md`、`jp.go`
- 未跟踪新增：`jp_test.go`（模块根，命中 allowed_paths「模块根目录新增 *_test.go」）
- 其余未跟踪项为框架/产物脚手架（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`coverage.out`），非业务代码，且 `artifacts/` 属 review 排除区。

**业务改动范围 = `jp.go` + `jp_test.go` + `README.md`，与计划 allowed_paths 完全一致，未触碰任何 forbidden_paths。**

## 目录与文件规则

计划 `constraints`：

- allowed_paths：`jp.go`、`test/cases/search.bats`、`模块根目录新增 *_test.go`、`README.md`
- forbidden_paths：`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`、`go.mod`、`go.sum`

核对：jp.go/README.md 修改命中 allowed_paths；jp_test.go 为模块根新增测试命中 allowed_paths；go.mod/go.sum 未改动，test/、scripts/、.github/ 未改动。无业务改动落入 forbidden_paths。

## 测试与文档核验

`jp_test.go` 新增 7 个 --query-alias 回归测试：`TestQueryAliasesMatchOriginalTable`（三映射与原文表一致）、`TestCLIJSONLQueryAliasMappings`（正确映射经真实子进程求值）、`TestCLIJSONLQueryAliasUnknown`（alias_k001/alias_k110/bogus 退出 1）、`TestCLIJSONLQueryAliasRejectsPositional`、`TestCLIJSONLQueryAliasRejectsExprFile`、`TestCLIQueryAliasRejectsOldMode`、`TestCLIJSONLHelpListsQueryAliasFlag`。`README.md` 新增「Query aliases」小节与三个映射表，并说明互斥与退出 1 语义。

## 格式与静态检查

- `gofmt -l jp.go jp_test.go` 无输出（退出码 0）
- `go vet ./...` 退出码 0

## 结论

**passed** —— 三个映射与本会话第一条原始消息的旧客户端查询别名表逐字一致；--query-alias 仅用于 --jsonl、与位置表达式及 -e/--expr-file 互斥、未知别名/无效组合退出 1；既有 JSONL 与旧单文档 CLI 行为保留；正确映射、未知别名与互斥选项测试及文档已补充；改动范围仅限 jp.go/jp_test.go/README.md，未触碰 forbidden_paths。
