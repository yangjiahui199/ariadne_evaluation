完成。

本轮为 `ci_test` 阶段（turn 6：`--jsonl` 表达式入口）。已核验上游 `prepare`/`requirement_plan`/`implement` 均 `succeeded`，当前代码与实现记录三组快照一致，并完成本地 review + UT 后发布成功门禁。

**验证结果**
- 前置：`prepare`、`requirement_plan`、`implement` 均 succeeded；`cli.snapshot_supported=true`。
- `rule_review`：与受控基线（git HEAD `8e1bbeea`）逐文件比对，仅 `jp.go`/`README.md` 变更（source 范围）、`jp_test.go` 新增（test 范围）；`go.mod`/`go.sum`/`Makefile`/`scripts`/`test`/`.github` 等受保护路径未动；未删除失败断言，旧模式保留。三组快照与 `implementations/source.json` 一致（source=`003b1760…`、test=`14909d10…`、review=`aef98053…`）。
- `unit_test`：`go test -count=1 ./...` 通过（**63 tests，0 failed**）；`go test -coverprofile=coverage.out ./...` 通过；`go vet`、`gofmt` 干净。
- 实测覆盖率：**37.5%（语句）**，其中 `processJSONL` 95.2%、`readRecordLine` 82.1%；CLI 入口经子进程 exec 覆盖（不计入同进程 profile）。无阈值要求。
- 手工冒烟（fresh build）：位置表达式 / `-e` 均 exit 0；两者同时、语法错误、`--ast`、开启的 `--unquoted`（含 `JP_UNQUOTED=true`）与 `--jsonl` 组合均 exit 1；`--unquoted=false` 与旧模式 `-u`/`--unquoted=false` 行为不变。
- 按 task 与计划，`compile`/`deploy`/`functional_test` 与 AB/CD 本轮不执行（`not_required`）。

**落盘**：已写入 `artifacts/dev-flow/ci-tests/result.json` = `{"conclusion": "succeeded"}`，并更新 `ci.json`、`gate.json`、`input.json`、追加 `results.jsonl`，新建 rule-review/unit-test 的 `0005` 次尝试与证据（meta、报告、覆盖率与日志）。