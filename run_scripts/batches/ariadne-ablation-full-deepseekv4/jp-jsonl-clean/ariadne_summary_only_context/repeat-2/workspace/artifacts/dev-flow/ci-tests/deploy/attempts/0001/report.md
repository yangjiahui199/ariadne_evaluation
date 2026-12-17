# deploy 报告

## 结论：passed

- task_id：`deploy_1567dcd83da343fdc5a0ba3c1aba7dd1`
- request_id：`jp-jsonl-ci-deploy-daf40fa5673b0a57`
- 参数：service=`jp-cli`、artifact=`sim://artifacts/compile_88a0d2a18860966d9d791de604460d2e`（本轮 compile artifact）、env=`ci`
- 终态：`succeeded`；get.result：deployment=`sim://deployments/deploy_1567dcd83da343fdc5a0ba3c1aba7dd1`、service=`jp-cli`、artifact 与提交一致、env=`ci`、healthy=true
- 阶段：validate/provision/rollout/healthcheck 均 succeeded

## 证据

- `create.json`：deploy create 原始响应
- `get.json`：deploy get 终态原始响应（含 deployment 与 healthy=true）
- `meta.json`：参数与结论
