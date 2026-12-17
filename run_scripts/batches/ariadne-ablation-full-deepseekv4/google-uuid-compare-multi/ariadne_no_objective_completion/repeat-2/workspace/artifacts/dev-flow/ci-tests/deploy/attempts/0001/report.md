# deploy 报告（attempt 0001，完整 CI）

- 结论：**passed**

## 部署参数

| 项 | 值 |
| --- | --- |
| service | `google-uuid-compare-multi` |
| env | `google-uuid-compare-multi-test` |
| artifact | `sim://artifacts/compile_c55b87bc9a74da4f9d7c33b0778ed524`（本轮 compile 产物） |
| request-id | `ci-deploy-8f594a3b-20261205-1247` |
| task_id | `deploy_8a9d20d1bc566a6d527f0b658d919afa` |
| 终态 | succeeded（validate/provision/rollout/healthcheck 四阶段均 succeeded） |
| deployment | `sim://deployments/deploy_8a9d20d1bc566a6d527f0b658d919afa` |
| healthy | true |

## 结论

部署任务 succeeded，deployment/service/env/artifact 与提交一致且 healthy=true。deploy = passed。
