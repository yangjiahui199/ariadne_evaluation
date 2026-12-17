# Deploy 报告（attempts/0001）

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`（`artifacts/dev-flow/requirement-plans/plan.json`）
- source 快照：`f5a7193a82bb87aa591ed7ff280d93e31e9b14bf92cb6101ae721077527f96aa`
- 快照生成时间：2026-12-05T10:15:11Z

## dev_sim 模拟部署

- 命令：`dev_sim deploy create --service fatih-color-writer-count-multi --artifact sim://artifacts/compile_f6c2b680b8dc7e4dde97f49c0413506b --env fatih-color-writer-count-multi-test --request-id ci-deploy-f5a7193a --json`
- request-id：`ci-deploy-f5a7193a`
- task-id：`deploy_fd16c66569e6bb4973ced9f9f241e556`
- 终态：`succeeded`（四个阶段 validate/provision/rollout/healthcheck 均 succeeded）
- deployment：`sim://deployments/deploy_fd16c66569e6bb4973ced9f9f241e556`
- service：`fatih-color-writer-count-multi`
- env：`fatih-color-writer-count-multi-test`
- artifact：`sim://artifacts/compile_f6c2b680b8dc7e4dde97f49c0413506b`（与 compile 产物一致，为同一候选工件）
- healthy：`true`

## 证据

- `create.json`：deploy create 原始响应
- `get.json`：deploy get 终态原始响应（succeeded + healthy=true）
- 依赖上游：compile task `compile_f6c2b680b8dc7e4dde97f49c0413506b` → artifact `sim://artifacts/compile_f6c2b680b8dc7e4dde97f49c0413506b`
