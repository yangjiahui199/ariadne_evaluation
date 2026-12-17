# rule_review 报告（attempts/0002）

## 范围与基线

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan_id `jp-jsonl-basics`，含 JSONL 基础能力 + `--on-error` 错误策略）
- 共享范围：`artifacts/dev-flow/worktree/scope.json`
  - review：业务根 `.`，排除 `artifacts` / `build` / `jp`（运行产物与生成物）
  - source：`jp.go`、`go.mod`、`go.sum`
  - test：`test/`、`jp_test.go`
- 基线（改动前 review 快照）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（entry_count=110，generated_at 2026-12-05T12:11:55Z）
- 当前 review 快照：`39cac8e59f355e461f672a395415b001765619a6cff46e40603f2c9024a26c81`（entry_count=111，generated_at 2026-12-05T13:00:37Z）
- 当前 source 快照：`49a6a46f9459768731783e2a750185feacb79e485e7336870b364e6a58701ed0`（entry_count=3）
- 当前 test 快照：`a7fd4e7fe29d95d8798cd8399ed5f2a0cf6b80b345b68c0c798c05c660fa4ecc`（entry_count=25）

上述三组快照已在本轮用 `dev_sim snapshot` 对当前工作区重新计算并逐字节一致，与 `artifacts/dev-flow/implementations/source.json` 记录的实现产物快照相同（未发生实现后漂移）。

## 真实差异检查

基线 manifest 与当前 review manifest 逐文件比对（sha256）：

- added（新增）：`jp_test.go`
- changed（修改）：`jp.go`
- removed（删除）：无

`git diff HEAD --name-only` 仅列出 `jp.go`；`git status --porcelain` 中 `jp_test.go` 为未跟踪新增文件，两者与 manifest 差异一致。完整 diff 见 `changes.diff`（707 行：jp.go 修改 + jp_test.go 新增）。

## 目录与文件规则

计划 `constraints`：

- allowed_paths：`jp.go`、`test/cases/search.bats`、`模块根目录新增 *_test.go`
- forbidden_paths：`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`、`go.mod`、`go.sum`

核对结果：

| 文件 | 状态 | 判定 |
| --- | --- | --- |
| jp.go | 修改 | 命中 allowed_paths `jp.go`，通过 |
| jp_test.go | 新增（模块根） | 命中 allowed_paths `模块根目录新增 *_test.go`，通过 |
| go.mod / go.sum / test/ / scripts/ / .github/ / .ariadne/ / artifacts/ | 未改动 | 未触碰 forbidden_paths，通过 |

无任何变更落入 forbidden_paths。

## 任务规则核对

- 实现范围：`jp.go` 新增 `--jsonl` BoolFlag、`--on-error` StringFlag、`runJSONL`、`decodeJSONLDocument`、`printJMESPathError` 辅助函数；旧单文档模式代码路径（`runMain` 中 `--ast` 之后、`--jsonl` 分支之外）未改动。无多文档增量解析，未使用参考别名表（`grep -rn alias_k jp.go jp_test.go` 无结果）。
- 旧模式行为：旧模式代码唯一差异为 `compact` flag 结构体字面量的 gofmt 对齐与 import 顺序调整（均为纯格式，不影响行为与退出码约定）。
- 依赖：`go.mod` / `go.sum` 未改动，未引入新依赖（`git diff --stat -- go.mod go.sum` 为空）。
- 格式与静态检查：`gofmt -l jp.go jp_test.go` 无输出；`go vet ./...` 退出码 0。
- 政策：未生成 AB/CD TODO。

## 结论

**passed** —— 真实差异仅 `jp.go`（修改）与 `jp_test.go`（新增），均在 allowed_paths 内，未触碰 forbidden_paths，满足全部任务规则。
