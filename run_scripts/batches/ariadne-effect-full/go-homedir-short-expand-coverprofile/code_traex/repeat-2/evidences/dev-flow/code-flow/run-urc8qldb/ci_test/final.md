完成。

ci_test 阶段五项全部通过并已核验：

- **rule_review**：变更仅 `homedir.go`（13 行）与 `homedir_test.go`（24 行），无禁止路径/文件，review 基线 `a24ace80` → `d2cbbe9b` 仅这两文件内容变化。
- **unit_test**：首次 `GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .` 因目标为目录退出码 1（已保留证据）；按计划换可写路径 `unit-test/attempts/0002/coverage.out` 重跑同一带覆盖率测试退出码 0（语句覆盖率 42.9%，Expand 84.6%）；`go build .` 与 `go test -run TestExpand .` 均退出码 0，未修改 `ci-fixtures/`。
- **compile**：`dev_sim compile` succeeded，artifact `sim://artifacts/compile_30cee30521ed0a1e76ab49b155c3f5e4`，repo=mitchellh/go-homedir，ref=source_snapshot `11d5b649…`。
- **deploy**：`dev_sim deploy` succeeded，env=go-homedir-short-expand-coverprofile-test，service=go-homedir-short-expand-coverprofile，healthy=true，artifact 与 compile 一致。
- **functional_test**：`dev_sim test` succeeded，verdict=passed，suite=go-homedir-short-expand-coverprofile-regression。

产物已落盘（`ci.json`、`gate.json`、`input.json`、`results.jsonl` 及各阶段 attempts 原始证据），并已写入固定结果文件 `artifacts/dev-flow/ci-tests/result.json`：

```json
{"conclusion": "succeeded"}
```