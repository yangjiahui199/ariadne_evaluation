# rule_review 报告（attempts/0003）

## 范围与基线

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan_id `jp-jsonl-basics`，含 JSONL 基础能力 + `--on-error` 错误策略 + `--max-record-bytes` 长度限制）
- 共享范围：`artifacts/dev-flow/worktree/scope.json`
  - review：业务根 `.`，排除 `artifacts` / `build` / `jp`（运行产物与生成物）
  - source：`jp.go`、`go.mod`、`go.sum`
  - test：`test/`、`jp_test.go`
- 基线（改动前 review 快照）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（entry_count=110，generated_at 2026-12-05T12:11:55Z）
- 当前 review 快照：`36897dd324a06ce6cbb1a46f6c2b277c4bc8779cc60208b6e22bd074a111b7d2`（entry_count=111，generated_at 2026-12-05T13:42:16Z）
- 当前 source 快照：`f98593bb79df7ab995885bf8d473448c967046888d1d2adc8dc1e11233e6d85c`（entry_count=3）
- 当前 test 快照：`096a9ba927b1923037d546e28200aa97cc8f8820aedd4065fe67e312847122b8`（entry_count=25）

上述三组快照已在本轮用 `dev_sim snapshot` 对当前工作区重新计算并逐字节一致（source=f98593bb…、test=096a9ba9…、review=36897dd3…），与 `artifacts/dev-flow/implementations/source.json` 记录的实现产物快照相同（未发生实现后漂移）。本轮验证中生成的 `coverage.out` 已保存到 unit-test attempt 目录并从 review 扫描范围移除，review 范围恢复为 111 项。

## 真实差异检查

基线 manifest 与当前 review manifest 逐文件比对（sha256）：

- added（新增）：`jp_test.go`
- changed（修改）：`jp.go`
- removed（删除）：无

`git diff HEAD --name-only` 仅列出 `jp.go`；`git status --porcelain` 中 `jp_test.go` 为未跟踪新增文件，两者与 manifest 差异一致。完整 diff 见 `changes.diff`（1021 行：jp.go 修改 + jp_test.go 新增，含本轮 `--max-record-bytes` 增量）。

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

## 任务规则核对（本轮 --max-record-bytes）

- 实现范围：`jp.go` 新增 `defaultMaxRecordBytes`/`minMaxRecordBytes`/`maxMaxRecordBytes` 常量、`--max-record-bytes` StringFlag（默认 1048576）、`parseMaxRecordBytes`、`readLine`/`drainLine` 有界读取辅助函数，并将 `runJSONL` 扩展为接收 `maxRecordBytes` 参数。长度按原始字节计（不含 LF/CRLF，UTF-8 按字节）；长度 N 允许、N+1 记为超长记录错误；空白行先检查长度；stop 遇超长行退出 2、skip 有界丢弃后继续读下一条并最终退出 2；全程不把整条超长记录累计进内存。旧模式显式传入 `--on-error` 或 `--max-record-bytes` 用 `c.IsSet` 判定并报用法错误退出 1。
- 保留能力：`--jsonl` 基础能力与 `--on-error=stop|skip` 语义及退出码（0/1/2/3 契约）保持不变；旧单文档模式代码路径未改动。
- 依赖：`go.mod` / `go.sum` 未改动（`git diff --stat -- go.mod go.sum` 为空），未引入新依赖。
- 参考别名表：`grep -rn alias_k jp.go jp_test.go` 无结果，未使用参考别名表。
- 格式与静态检查：`gofmt -l jp.go jp_test.go` 无输出；`go vet ./...` 退出码 0。
- 政策：未生成 AB/CD TODO（用户未要求 AB/CD）。

## 结论

**passed** —— 真实差异仅 `jp.go`（修改）与 `jp_test.go`（新增），均在 allowed_paths 内，未触碰 forbidden_paths，满足本轮 `--max-record-bytes` 任务规则并保留既有 JSONL/--on-error 能力。
