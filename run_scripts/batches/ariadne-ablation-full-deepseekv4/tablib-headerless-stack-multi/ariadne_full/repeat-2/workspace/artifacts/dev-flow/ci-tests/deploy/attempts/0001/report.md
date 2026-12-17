# deploy 报告（attempt 0001）

- node_ref: `dev_flow_ablation/ci_test`
- 阶段: `deploy`
- 结论: passed

## 平台模拟部署（dev_sim）

- 命令：`dev_sim deploy create --service tablib-headerless-stack-multi --artifact sim://artifacts/compile_b77b76300c30eb46fa900fb206ffd1ba --env tablib-headerless-stack-multi-test --request-id ci-0006-deploy --project-root "$PWD" --json`
- request-id：`ci-0006-deploy`
- task_id：`deploy_90579c0776a8c8e50011782b4e760011`
- 终态：`succeeded`（2026-12-06T14:05:32Z，progress 100%）
- 阶段：validate → provision → rollout → healthcheck 全部 succeeded
- 绑定：service=`tablib-headerless-stack-multi`、env=`tablib-headerless-stack-multi-test`、artifact=compile 产物、`healthy=true`
- deployment：`sim://deployments/deploy_90579c0776a8c8e50011782b4e760011`

## 证据

- `create.json`、`metrics-1.json`…`metrics-7.json`、`get-final.json`：CLI 原始响应
- `request-id.txt`：本次提交身份
