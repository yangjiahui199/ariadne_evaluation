# CI 第 9 轮完整执行日志（full CI）

## 结论

conclusion=succeeded，ci_action=tested。五项子阶段（rule_review/unit_test/compile/deploy/functional_test）与 artifact_alignment 全部 passed。

## 本地阶段（本轮重新实测，非复用）

- rule_review（attempt 0008）：review_snapshot=0745c90e…（112 entries），baseline 60dd2ef9…（110 entries）。差异仅 added: jp_test.go、test/cases/jsonl.bats；modified: jp.go、README.md；无 removed。全部落在允许路径，无违规。passed。
- unit_test（attempt 0008）：`go test -count=1 ./...` 退出 0；`go test -count=1 -coverprofile=coverage.out ./...` 退出 0，实测 statement 覆盖率 48.1%（不设额外阈值）。passed。
- 本地构建：`make build`（go build ./...）退出 0；`go build -o jp .` 退出 0。
- 本地功能命令：`make test` 退出 0（bats 55 条：54 ok + 1 既有 skip；jp-compliance 全部通过）。

## 平台阶段（dev_sim，均为本轮新提交）

- compile：task `compile_ff6e9a901d0fc9657f4d26afb7e3b858`（request-id `ci-r9-compile-20261205T152829Z`），repo=github.com/jmespath/jp，ref=source_snapshot f2e86070…，target=default。succeeded（15:28→16:18Z），artifact=`sim://artifacts/compile_ff6e9a901d0fc9657f4d26afb7e3b858`。
- deploy：task `deploy_c362bbb4397dfa3b7d77696c7d258a08`（request-id `ci-r9-deploy-20261205T161930Z`），service=jp-multi-cli，artifact=sim://artifacts/compile_ff6e9a901d0fc9657f4d26afb7e3b858，env=jp-multi-test。succeeded（16:19→16:41Z），healthy=true，deployment=`sim://deployments/deploy_c362bbb4397dfa3b7d77696c7d258a08`。
- functional_test：task `test_da7ae50ddf37962635c92fd98be10fdc`（request-id `ci-r9-func-20261205T164230Z`），suite=jp-multi-functional，env=jp-multi-test，service=jp-multi-cli。succeeded（16:42→17:31Z），verdict=passed，report=`sim://reports/test_da7ae50ddf37962635c92fd98be10fdc`。

## 监控

三个平台任务均按 5 分钟间隔由 Agent 查询 metrics/status，无 error_metrics 异常（error_count=0、incident=null），终态用 get 核验参数与结果。全程无失败、无重试、无取消。

## artifact_alignment 核验

- compile.ref = source_snapshot f2e86070…；deploy.artifact = compile.artifact；functional_test 运行在 deploy.deployment 上；service/env/suite 一致；verdict=passed。alignment passed。
