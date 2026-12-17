# deploy 报告（attempt 0001，T9）

- 节点：`dev_flow_ablation/ci_test`
- 阶段：`deploy`
- 生成时间（UTC）：2026-12-05T16:46:00Z
- 结论：`passed`

## 提交参数

- request-id：`t9-ci-deploy-5312e060-20261205T160606Z`
- task id：`deploy_4b1bde2184fafcedd9fefc84dd013188`
- `--service jmespath-python-cache-eviction-multi --artifact sim://artifacts/compile_24941dd54f95046fe529a001c1f7eb01 --env jmespath-python-cache-eviction-multi-test`

## 结果

- 监控：提交后立即 `metrics`，此后每 5 分钟周期查询（共 9 次 metrics 观测），最终 `status=succeeded`、`progress_percent=100`、`stages_succeeded=4/4`。
- 阶段：validate ✓ → provision ✓ → rollout ✓ → healthcheck ✓
- `get.result`：`healthy=true`，`deployment=sim://deployments/deploy_4b1bde2184fafcedd9fefc84dd013188`，`service/artifact/env` 与提交一致。

## 依赖

- 候选工件 `sim://artifacts/compile_24941dd54f95046fe529a001c1f7eb01` 来自 compile 任务 `compile_24941dd54f95046fe529a001c1f7eb01`（`--ref` 为 `5312e060…`）。

结论：`passed`。
