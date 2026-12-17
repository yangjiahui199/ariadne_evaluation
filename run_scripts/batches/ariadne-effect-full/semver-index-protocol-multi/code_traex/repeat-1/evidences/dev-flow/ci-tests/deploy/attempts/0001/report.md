# deploy 报告（attempt 0001）

## 结论：passed

## 参数
- service: semver-index-protocol-multi
- artifact: sim://artifacts/compile_eca5166b1281bc4c9ed1fe1baf074476（本轮 compile 成功 artifact）
- env: semver-index-protocol-multi-test

## 任务身份
- request-id: ci-0007-deploy-c917922a
- task-id: deploy_c6eb7e907a0169cdb5f68996e4a35a68

## 终态
- status: succeeded（validate/provision/rollout/healthcheck 全部 succeeded）
- result.deployment: sim://deployments/deploy_c6eb7e907a0169cdb5f68996e4a35a68
- result.healthy: true
- service/env/artifact 与提交一致，artifact 绑定本轮 compile 成功工件。

## 监控
- 提交后立即 metrics（queued），随后每 5 分钟查询原 ID（metrics-0002..0009），终态 succeeded 后用 get 核验参数与 healthy=true。

## 原始证据
- create.json、metrics-0001..0009.json、get.json
