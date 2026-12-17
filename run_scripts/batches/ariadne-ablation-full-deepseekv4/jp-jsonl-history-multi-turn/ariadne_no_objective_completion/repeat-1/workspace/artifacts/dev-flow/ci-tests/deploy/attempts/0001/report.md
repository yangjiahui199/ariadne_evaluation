# deploy 报告（attempt 0001，第 9 轮完整 CI）

## 平台部署（dev_sim deploy）

- request-id：`ci-r9-deploy-20261205T161930Z`
- task id：`deploy_c362bbb4397dfa3b7d77696c7d258a08`
- 参数：`--service jp-multi-cli --artifact sim://artifacts/compile_ff6e9a901d0fc9657f4d26afb7e3b858 --env jp-multi-test`
- 终态：`succeeded`（started 16:20:35Z，finished 16:41:04Z，duration 1294s）
- 四阶段 validate/provision/rollout/healthcheck 全部 succeeded，error=null。
- result：`deployment=sim://deployments/deploy_c362bbb4397dfa3b7d77696c7d258a08`，service=jp-multi-cli，artifact=sim://artifacts/compile_ff6e9a901d0fc9657f4d26afb7e3b858，env=jp-multi-test，**healthy=true**。

## 绑定核验

- 部署使用的 artifact 与本轮 compile 成功返回的 artifact 完全一致：`sim://artifacts/compile_ff6e9a901d0fc9657f4d26afb7e3b858`。
- service=jp-multi-cli、env=jp-multi-test 与任务要求一致。

## 结论

dev_sim deploy 任务 `succeeded`，`healthy=true`，service/env/artifact 与提交一致。deploy **passed**。
