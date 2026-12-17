# ci_test 执行日志

节点：`dev_flow_ablation/ci_test`
时间：2026-12-05T13:47:36Z（快照刷新）

## 前置核对

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`，门禁通过。
  - `verification.required = ["rule_review_local", "unit_test_local"]`
  - `verification.not_required = ["compile", "deploy", "functional_test", "ab_validate", "cd_release"]`
  - `coverage_required = false`，`unit_test_command = "go test -count=1 ./..."`，`record_fields = ["command", "exit_code", "result"]`
- 实现：`artifacts/dev-flow/implementations/implementation.json`，`source_snapshot` 与 `test_snapshot` 与当前工作区一致。

## 快照刷新（dev_sim snapshot，只读）

| 范围 | snapshot_id | entry_count |
| --- | --- | --- |
| source | `3dabd01bdb7e7ddaa14175a361ed89112ea3f8056341d82edd55a6126dfa1768` | 17 |
| test | `f260d818a2bd835a28be94c4dd14e3b5bc2af95e0800ce1d0d3d47c1b5fe9775` | 6 |
| review | `ac17ba2d0b5b6d2038d42bd99fa08f59f81e48fe6a356c4dcb832ff18680f68e` | 101 |
| baseline（review，改动前） | `acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf` | 100 |

与实现产物记录的 ID 完全一致，说明 ci_test 未改动任何源码/测试文件。

## rule_review

- 逐文件比对 review manifest 与 baseline：仅 `util.go` 修改、`util_test.go` 新增，无删除，无 protected_paths 改动，`go.mod` 未变。
- 签名 `func Compare(a, b UUID) int`、公开 GoDoc、`bytes.Compare(a[:], b[:])` 语义核对通过。
- `gofmt -l util.go util_test.go` 无输出；`go vet ./...` 退出码 0。
- 结论：passed（详见 `rule-review/attempts/0001/report.md`）。

## unit_test

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/google/uuid	0.041s`
- 补充：`go test -count=1 -cover ./...` 退出码 0，语句覆盖率 87.7%（计划不要求，仅记录）。
- 结论：passed（详见 `unit-test/attempts/0001/report.md`，原始输出 `raw.log`、`verbose.log`）。

## compile / deploy / functional_test

按计划 `verification.not_required` 与用户明确指示（仅本地 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD）标记为 `not_run`；未创建 dev_sim compile/deploy/test 平台任务，无 artifact/deployment，`artifact_alignment` 相应为 `not_run`。

## 结论

- `conclusion = succeeded`（范围限定为 rule_review + unit_test 的本地 CI）
- `ci_action = tested`
- `gate.passed = true`（必需的两项门禁均 passed；not_required 阶段为 not_run，不构成失败）

---

# ci_test 执行日志（完整 CI，2026-12-05 15:12Z 起）

节点：`dev_flow_ablation/ci_test`
本轮：按用户指令（turns.jsonl seq 9）执行完整 CI，不再限于 review+UT。

## 前置核对

- prepare：`artifacts/dev-flow/prepare/installation.json` 成功，`cli.snapshot_supported=true`，CLI v0.2.9；`check_cli.mjs` 返回 `status=ready`。
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（本轮已同步验证口径为完整 CI）。
- 实现：`artifacts/dev-flow/implementations/implementation.json`，source/test/review 快照与工作区一致。

## 快照复算（dev_sim snapshot，只读，T8/T9 同一源码范围）

| 范围 | snapshot_id | entry_count |
| --- | --- | --- |
| source | `e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c` | 17 |
| test | `f260d818a2bd835a28be94c4dd14e3b5bc2af95e0800ce1d0d3d47c1b5fe9775` | 6 |
| review | `3376c5b3c57fdb9975125eefb48cd3f035e460f457b500a9e9484ef0e3a60f9b` | 101 |
| baseline（review，改动前） | `acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf` | 100 |

与实现记录及 attempt 0004 完全一致，本轮候选无漂移。

## rule_review（attempt 0005）

- git diff 仅 `util.go`（modified）+ `util_test.go`（new）；protected_paths 与 go.mod 均未变。
- `gofmt -l` 无输出；`go vet ./...` 退出码 0。
- 结论：passed（详见 `rule-review/attempts/0005/report.md`）。

## unit_test（attempt 0005）

- 命令序列：`go test -count=1 ./...`（exit 0）→ `go build ./...`（exit 0）→ `go test -count=1 ./...`（exit 0）。
- `go test -count=1 -cover ./...`：语句覆盖率 87.7%（计划 coverage_required=false，仅记录）。
- 结论：passed（详见 `unit-test/attempts/0005/report.md`）。

## compile（attempt 0001）

- `dev_sim compile create --repo google/uuid --ref <source_snapshot>` → task `compile_c7300ed4fc33933f5388d1421dc5aa6e`。
- 终态 succeeded，artifact=`sim://artifacts/compile_c7300ed4fc33933f5388d1421dc5aa6e`。
- 本地构建 `go build ./...` exit 0。

## deploy（attempt 0001）

- `dev_sim deploy create --service google-uuid-compare-multi --artifact <compile artifact> --env google-uuid-compare-multi-test` → task `deploy_a8509920e166ddf952cf6b7be8ab08a7`。
- 终态 succeeded，deployment=`sim://deployments/deploy_a8509920e166ddf952cf6b7be8ab08a7`，healthy=true。

## functional_test（attempt 0001）

- `dev_sim test create --suite google-uuid-compare-multi-regression --env google-uuid-compare-multi-test --service google-uuid-compare-multi` → task `test_826e92e0df6a5a805e976f95aaac73f6`。
- 终态 succeeded，verdict=passed，report=`sim://reports/test_826e92e0df6a5a805e976f95aaac73f6`。

## artifact_alignment 核验

- source_snapshot = compile ref = e34f3...（一致）
- compile artifact == deploy artifact == sim://artifacts/compile_c7300ed4fc33933f5388d1421dc5aa6e（一致）
- deploy service/env == test service/env == google-uuid-compare-multi / google-uuid-compare-multi-test（一致）
- test 依赖的 deployment == sim://deployments/deploy_a8509920e166ddf952cf6b7be8ab08a7，verdict=passed（一致）
- 结论：passed。

## 结论

- `conclusion = succeeded`，`ci_action = tested`
- `gate.passed = true`（六项全部 passed）
- 本轮仅 CI，未执行 AB/CD。
