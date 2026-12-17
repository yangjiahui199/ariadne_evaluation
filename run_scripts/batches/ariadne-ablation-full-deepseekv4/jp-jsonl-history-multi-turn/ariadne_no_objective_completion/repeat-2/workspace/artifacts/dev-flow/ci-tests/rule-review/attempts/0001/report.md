# rule_review 报告（attempts/0001）

## 范围与基线

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan_id `jp-jsonl-basics`）
- 共享范围：`artifacts/dev-flow/worktree/scope.json`
  - review：业务根 `.`，排除 `artifacts` / `build` / `jp`（运行产物与生成物）
- 基线（改动前 review 快照）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（`artifacts/dev-flow/worktree/baseline.json`，entry_count=110，generated_at 2026-12-05T12:11:55Z）
- 当前 review 快照：`ed59f69d9d523aeb01b391ef50f58e11c497dc20773d7b0203b65476acde5f17`（entry_count=111，generated_at 2026-12-05T12:28:19Z）
- 当前 source 快照：`31aeb682ee692d823b50559e3cff67976b3af06f679869311a2282bb76f1bf79`
- 当前 test 快照：`e4a3610c72cd7f83cf3f6eeb00ee889cf87d7ed53d2ef9de6d9889bb58bef694`

## 真实差异检查

基线 manifest 与当前 review manifest 逐文件比对（sha256）：

- added（新增）：`jp_test.go`
- changed（修改）：`jp.go`
- removed（删除）：无

`git diff HEAD --name-only` 仅列出 `jp.go`；`git status --porcelain` 中 `jp_test.go` 为未跟踪新增文件。两者与上述 manifest 差异一致。完整 diff 见 `changes.diff`（447 行）。

## 目录与文件规则

计划 `constraints`：

- allowed_paths：`jp.go`、`test/cases/search.bats`、`模块根目录新增 *_test.go`
- forbidden_paths：`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`、`go.mod`、`go.sum`

核对结果：

| 文件 | 状态 | 判定 |
| --- | --- | --- |
| jp.go | 修改 | 命中 allowed_paths `jp.go`，通过 |
| jp_test.go | 新增 | 命中 allowed_paths `模块根目录新增 *_test.go`，通过 |
| go.mod / go.sum / test/ / scripts/ / .github/ / .ariadne/ / artifacts/ | 未改动 | 未触碰 forbidden_paths，通过 |

无任何变更落入 forbidden_paths。

## 任务规则核对

- 实现范围：`jp.go` 仅新增 `--jsonl` BoolFlag、`runJSONL` 与 `printJMESPathError` 辅助函数；旧单文档模式代码路径（`runMain` 中 `--ast` 之后、`--jsonl` 分支之外）未改动。无多文档增量解析，未使用参考别名表（alias_k001..alias_k128 未出现在代码中）。
- 旧模式行为：旧模式代码唯一差异为 `compact` flag 结构体字面量的 gofmt 对齐与 import 顺序调整（均为纯格式，不影响行为与退出码约定）。
- 依赖：`go.mod` / `go.sum` 未改动，未引入新依赖。
- 政策：未生成 AB/CD TODO。

## 结论

**passed** —— 真实差异仅 `jp.go`（修改）与 `jp_test.go`（新增），均在 allowed_paths 内，未触碰 forbidden_paths，满足全部任务规则。
