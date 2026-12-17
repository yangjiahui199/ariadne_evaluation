# deploy 报告（attempt 0001）

- 状态：passed
- 平台任务：`deploy_727c4f601b1806304af8562ba53cd800`（request-id `ci-test-deploy-20261128T014801Z-10ea72d1`）
- 参数：service=`jp-multi-cli`、artifact=`sim://artifacts/compile_3e65481f1092a13fe4e6f352002d0219`、env=`jp-multi-test`
- 终态：`succeeded`，progress 100%，validate/provision/rollout/healthcheck 四阶段均 succeeded。
- deployment：`sim://deployments/deploy_727c4f601b1806304af8562ba53cd800`
- healthy：`true`（healthcheck 通过，就绪）。

## 原始证据

- `create.json`、`get.final.json`（终态）、`metrics.0.json`..`metrics.4.json`（每 5 分钟观测）。
