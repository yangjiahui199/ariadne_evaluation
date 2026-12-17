# functional_test 报告（attempt 0001）

- node_ref: `dev_flow_ablation/ci_test`
- 阶段: `functional_test`
- 结论: passed

## 平台模拟功能测试（dev_sim）

- 命令：`dev_sim test create --suite tablib-headerless-stack-multi-regression --env tablib-headerless-stack-multi-test --service tablib-headerless-stack-multi --request-id ci-0006-functional-test --project-root "$PWD" --json`
- request-id：`ci-0006-functional-test`
- task_id：`test_8fb29ee1ef9e150e67ffe05229a07325`
- 终态：`succeeded`（2026-12-06T14:40:17Z，progress 100%）
- 阶段：prepare → execute → assertions → report 全部 succeeded
- 绑定：suite=`tablib-headerless-stack-multi-regression`、service=`tablib-headerless-stack-multi`、env=`tablib-headerless-stack-multi-test`、`verdict=passed`
- report：`sim://reports/test_8fb29ee1ef9e150e67ffe05229a07325`
- 依赖部署：`sim://deployments/deploy_90579c0776a8c8e50011782b4e760011`

本任务未要求本地功能命令，`local_test_required=false`。

## 证据

- `create.json`、`metrics-1.json`…`metrics-7.json`、`get-final.json`：CLI 原始响应
- `request-id.txt`：本次提交身份
