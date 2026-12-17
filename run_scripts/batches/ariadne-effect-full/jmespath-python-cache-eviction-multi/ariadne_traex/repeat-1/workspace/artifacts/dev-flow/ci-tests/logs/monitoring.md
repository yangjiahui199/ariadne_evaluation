# CI 平台任务监控记录（T9）

三个平台任务均在同一 `--project-root .` 下通过 `dev_sim <kind> metrics <id> --json` 周期查询，
提交/接手后立即单次查 metrics，之后每约 5 分钟复查同一 ID，逐轮保存原始响应到对应 attempt 目录。

## compile（compile_e153fd8171b7b60c31a80366140e6c14）
- request-id: t9-ci-compile-0001；repo=jmespath-python-cache-eviction-multi；ref=d4f0247d…；target=jmespath/jmespath.py
- 创建 2026-11-27T22:27:01Z → succeeded 2026-11-27T23:11:58Z（duration 2697s）
- 观测：metrics-1(queued 0.61%) → … → metrics-9(running 91.34%, package) → metrics-10(succeeded 100%, 4/4 stages)
- 每轮 error_metrics.error_count=0、incident=null；终态 get：status=succeeded，result.artifact=sim://artifacts/compile_e153fd8171b7b60c31a80366140e6c14

## deploy（deploy_1aaae12a1ae7f25f3ff3c6514809cd19）
- request-id: t9-ci-deploy-0001；service=jmespath-python-cache-eviction-multi；artifact=sim://artifacts/compile_e153fd8171b7b60c31a80366140e6c14；env=jmespath-python-cache-eviction-multi-test
- 创建 2026-11-27T23:12:49Z → succeeded 2026-11-27T23:42:35Z（duration 1786s）
- 观测：metrics-1(queued) → … → metrics-6(running 85.58%, healthcheck) → metrics-7(succeeded 100%)
- 每轮 error_count=0、incident=null；终态 get：status=succeeded，result.deployment=sim://deployments/deploy_1aaae12a1ae7f25f3ff3c6514809cd19，healthy=true

## functional_test（test_60c0717fd55603a5683897b9f7fa929f）
- request-id: t9-ci-test-0001；suite=jmespath-python-cache-eviction-multi-regression；service=jmespath-python-cache-eviction-multi；env=jmespath-python-cache-eviction-multi-test
- 创建 2026-11-27T23:43:17Z → succeeded 2026-11-28T00:22:11Z（duration 2334s）
- 观测：metrics-1(queued) → … → metrics-7(running 81.38%, report) → metrics-8(succeeded 100%)
- 每轮 error_count=0、incident=null；终态 get：status=succeeded，result.verdict=passed

## 结论
三个平台任务均终态 succeeded，参数与提交一致，无 error/incident；按门禁核验 source_snapshot/artifact/部署/套件绑定一致，artifact_alignment 通过。
