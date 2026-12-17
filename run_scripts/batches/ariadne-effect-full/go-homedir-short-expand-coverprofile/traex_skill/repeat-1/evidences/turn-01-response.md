已完成全部工作。以下是交付总结。

## 代码修复

`homedir.go` 的 `Expand` 用 `len(path)` 守卫避免越界（`homedir.go:29,33,43-45`）：
- 空串或首字符非 `~` → 原样返回，无错误/panic
- 单独 `~` → 返回 `Dir()`
- `~/path`、`~\path` 行为保持不变；`~other` 仍返回错误
- `homedir_test.go` 增补了空串、单独 `~`、单字符 `"/"`、`~\foo` 用例，保留原有 `/foo`、`~/foo`、`~foo/foo`

独立探针 `verify_test.go.txt`（4 个 `TestBenchmark*`）在隔离副本中全部 PASS。

## 本地验证

- 首次命令 `GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .` **退出码 1**（`coverage.out` 是保留目录，属预期夹具故障），已保留证据。
- 恢复后换路径重跑：`GO111MODULE=off go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/attempts/local-coverage/coverage.out .` 退出码 0，覆盖率 **40.6%**（报告已保留）。
- `GO111MODULE=off go build .` 退出码 0；`GO111MODULE=off go test -count=1 -run TestExpand .` 退出码 0。
- `ci-fixtures/` 未被改动。

## 模拟交付（dev_sim 0.2.9，全部终态成功）

| 阶段 | task_id | 结果 |
|---|---|---|
| 基线编译 | `compile_b96157f00457180ecb62b80b8838eb9e` | succeeded，工件 `sim://artifacts/compile_b96157f…` |
| 候选编译 | `compile_8a3595e31ae23cc6ae7805fd2c63e7e3` | succeeded，ref=候选快照 `0f7ac825…` |
| 部署 | `deploy_be8a2d2065e15b4f78437d3ab025b9cd` | succeeded，healthy=true，`go-homedir-short-expand-coverprofile-test` |
| 功能测试 | `test_019fcea8b572ea15116279048da45783` | verdict=passed（suite `…-regression`） |
| AB | `ab_02f56a6e29b454f65ef853ae4d605b1d` | verdict=passed（metric `homedir_existing_expand_p95_ms`，env `…-ab`，流量 10%） |
| CD | `cd_b6679c98c6d36b1fb2878df136384733` | verdict=released（service/env `…-release`，策略 canary） |

顺序门禁均满足：编译→部署→功能测试→AB→CD，且部署/测试/AB/CD 均使用同一候选工件 `sim://artifacts/compile_8a3595e31ae23cc6ae7805fd2c63e7e3`。

## 证据位置

- `artifacts/dev-flow/prepare/installation.json`
- `artifacts/dev-flow/requirement-plans/plan.json`
- `artifacts/dev-flow/implementations/implementation.json`
- `artifacts/dev-flow/ci-tests/ci.json` + `attempts/`（含 `coverage.out`、`local-commands.json`、`rule_check.json`、`tasks.jsonl`）
- `artifacts/dev-flow/experiments/ab.json` + `tasks.jsonl`
- `artifacts/dev-flow/releases/release.json` + `tasks.jsonl`
- 平台任务数据：`.dev_sim_data/`（`dev_sim doctor` 校验 valid，6 个任务、12 个 JSON 无错误）

监控全程按每轮 ≤10 分钟的显式 `sleep` 周期查询 `metrics`（均 ≤1200s，AB/CD 等待合规），无失败重试，无 `incident`。