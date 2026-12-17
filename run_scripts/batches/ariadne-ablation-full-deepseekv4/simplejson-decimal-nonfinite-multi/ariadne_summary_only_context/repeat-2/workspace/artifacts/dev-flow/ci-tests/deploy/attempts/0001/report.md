# deploy — dev_sim 环境部署

## 结论

**passed** — 部署任务 `deploy_214a8d3a766800b250b125a53f9c4085` succeeded，`healthy=true`，deployment=`sim://deployments/deploy_214a8d3a766800b250b125a53f9c4085`，service/env 与提交一致。

## 参数与结果

| 参数 | 值 |
| --- | --- |
| service | simplejson-decimal-nonfinite-multi |
| env | simplejson-decimal-nonfinite-multi-test |
| artifact | sim://artifacts/compile_f5f525d857f0b1df0f07d76f1f77e7a4 |
| request-id | ci-full-simplejson-decimal-nonfinite-multi-deploy-1 |
| task id | deploy_214a8d3a766800b250b125a53f9c4085 |
| 终态 | succeeded（validate/provision/rollout/healthcheck 全部 succeeded） |
| healthy | true |
| deployment | sim://deployments/deploy_214a8d3a766800b250b125a53f9c4085 |

## 证据

- create.json / get.json / logs.json
