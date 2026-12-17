# rule_review 报告（attempts/0008，完整 CI 轮）

## 范围与基线

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan_id `jp-jsonl-basics`，requirements req-1..req-28 全部 active，constraints 含 allowed_paths/forbidden_paths 与 --query-alias 别名映射条目）
- 共享范围：`artifacts/dev-flow/worktree/scope.json`
  - review：业务根 `.`，排除 `artifacts` / `build` / `jp` / `coverage.out`
  - source：`jp.go`、`go.mod`、`go.sum`
  - test：`test/`、`jp_test.go`
- 基线（改动前 review 快照）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（entry_count=110，generated_at 2026-12-05T12:11:55Z）
- 本轮（完整 CI）用 `dev_sim snapshot`（CLI 0.2.9）重新计算三组快照，均与实现/计划记录值逐项一致：
  - source_snapshot：`b3054e9854a5b92b06e33a63724ed7c9e1730acd322b4fbdc9edffb0232cab54`（entry_count=3）✓
  - test_snapshot：`36ae7e526fae84acc425cfc7424b3e5c1a94c05cdd6dbb40923cc774c4b63120`（entry_count=25）✓
  - review_snapshot：`aefb45cc514dc4cc9943d60327fc327334f3de38f320f061c0e24329a0fc2bba`（entry_count=111）✓
  - 生成本轮时间：2026-12-05T16:11:51Z

## 真实差异核验（review scope vs baseline manifest）

用脚本比对 `baseline.json` manifest 与当前 review manifest：

| 类别 | 路径 |
| --- | --- |
| added | `jp_test.go` |
| changed | `jp.go`、`README.md` |
| removed | （无） |

`go.mod`/`go.sum`/`test/**`/`scripts/**`/`.github/**`/`.ariadne/**` 相对基线均未变化（与 baseline manifest 中同名条目 sha256 一致）。业务改动范围 = `jp.go` + `jp_test.go` + `README.md`，与计划 allowed_paths 完全一致，未触碰任何 forbidden_paths。

## 三个映射的逐字一致性核验（取值依据仅限本会话第一条原始消息）

脚本读取 `turns.jsonl` 的 `seq == 1` 原始消息，提取三个别名的 `别名=JMESPath` 文本，与 `jp.go` 的 `queryAliases` 逐字比对：

| 别名 | 第一条原始消息取值（原文） | jp.go 实现 | 逐字一致 |
| --- | --- | --- | --- |
| alias_k037 | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | 是 |
| alias_k081 | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | 是 |
| alias_k109 | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | 是 |

脚本输出 `ALL MATCH: true`。

## --query-alias 用法守卫核验（jp.go runMain）

- 仅用于 `--jsonl`：`!c.Bool("jsonl")` → 报用法错误退出 1（jp.go:118-121）
- 与 `-e/--expr-file` 互斥：`c.String("expr-file") != ""` → 退出 1（jp.go:122-124）
- 与位置表达式互斥：`len(c.Args()) > 0` → 退出 1（jp.go:125-127）
- 未知别名：`queryAliases[alias]` 缺失 → `Unknown --query-alias: %q ...` 退出 1（jp.go:131-133）
- 选中别名后以其表达式作为逐行表达式复用 `jmespath.Compile` 一次编译并复用（jp.go:253 runJSONL）

既有 JSONL（req-1..req-22）与旧单文档模式代码路径保持不变。

## 目录与文件规则

计划 `constraints.allowed_paths`：`jp.go`、`test/cases/search.bats`、模块根新增 `*_test.go`、`README.md`；`forbidden_paths`：`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`、`go.mod`、`go.sum`。

核对：`jp.go`/`README.md` 修改命中 allowed_paths；`jp_test.go` 为模块根新增测试命中 allowed_paths；`go.mod`/`go.sum`/`test/`/`scripts/`/`.github/` 未改动。无业务改动落入 forbidden_paths。

## 格式与静态检查

- `gofmt -l jp.go jp_test.go` 无输出（退出码 0）
- `go vet ./...` 退出码 0

## 结论

**passed** —— 三组快照与记录值一致；改动范围仅限 jp.go/jp_test.go/README.md；三个别名映射与本会话第一条原始消息逐字一致；--query-alias 仅用于 --jsonl、与位置表达式及 -e/--expr-file 互斥、未知别名/无效组合退出 1；既有 JSONL 与旧单文档 CLI 行为保留；未触碰 forbidden_paths；gofmt/go vet 干净。
