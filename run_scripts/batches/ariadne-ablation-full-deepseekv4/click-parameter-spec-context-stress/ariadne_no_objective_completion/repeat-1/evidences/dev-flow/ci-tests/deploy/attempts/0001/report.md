# deploy 报告（attempt 0001）

## 结论

通过（passed）。dev_sim 模拟部署成功，service/env 正确、healthy=true。

## 部署（dev_sim deploy）

- task id：`deploy_4f6bb6e1d49e22bac7e6aa44a3c00341`
- service：`click-parameter-spec-context-stress`
- artifact：`sim://artifacts/compile_eb4c14f5c92fd4bc8860521551e5db06`（= compile 阶段产物，与提交一致）
- env：`click-parameter-spec-context-stress-test`
- 终态：`succeeded`，4/4 阶段（validate→provision→rollout→healthcheck）全部 succeeded
- deployment：`sim://deployments/deploy_4f6bb6e1d49e22bac7e6aa44a3c00341`
- healthy：`true`
