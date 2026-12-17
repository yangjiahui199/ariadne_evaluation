# deploy — 部署阶段报告

- 结论：passed
- 终态：`succeeded`（progress 100%，validate/provision/rollout/healthcheck 四阶段均 succeeded）

## 部署参数与结果

| 项 | 值 |
| --- | --- |
| request-id | ci-deploy-20261205T222225Z-6158 |
| task id | deploy_8b9750f95b2664ae89a1d2672464b92b |
| service | more-itertools-strict-venv-file-collision |
| artifact | sim://artifacts/compile_43af08729c6644a3dac65d867ceebc18 |
| env | more-itertools-strict-venv-file-collision-test |
| deployment | sim://deployments/deploy_8b9750f95b2664ae89a1d2672464b92b |
| healthy | true |

## 监控记录

每 5 分钟一次 metrics 查询（metrics-0001 … metrics-0007），无 error_metrics；最终 `get` 返回 status=succeeded 且 healthy=true。artifact 与 compile 阶段产物一致，env/service 与任务要求一致。
