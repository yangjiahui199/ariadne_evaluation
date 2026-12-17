# functional_test 报告（attempt 0001）

## 结论：passed

## 参数
- suite: semver-index-protocol-multi-regression
- service: semver-index-protocol-multi
- env: semver-index-protocol-multi-test（本轮 deploy 成功环境）

## 任务身份
- request-id: ci-0007-test-c917922a
- task-id: test_2d52ec91d851fcb6428e742bbbd9f759

## 依赖
- 依赖 deploy task deploy_c6eb7e907a0169cdb5f68996e4a35a68（sim://deployments/deploy_c6eb7e907a0169cdb5f68996e4a35a68），已 succeeded healthy=true。

## 终态
- status: succeeded（prepare/execute/assertions/report 全部 succeeded）
- result.report: sim://reports/test_2d52ec91d851fcb6428e742bbbd9f759
- result.verdict: passed
- suite/service/env 与提交一致，env 绑定本轮 deploy 环境。

## 监控
- 提交后立即 metrics（queued），随后每 5 分钟查询原 ID（metrics-0002..0009），终态 succeeded 后用 get 核验 verdict=passed。

## 原始证据
- create.json、metrics-0001..0009.json、get.json
