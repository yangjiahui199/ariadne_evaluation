# deploy attempt 0001

- 阶段: deploy
- service: `pygments-kotlin-companion-multi`
- env: `pygments-kotlin-companion-multi-test`
- artifact: `sim://artifacts/compile_13634608a95f1cc61aa88f3052ed9e87`（本轮 compile 的同一候选工件）
- request-id: `t9-ci-deploy-companion-multi`
- task_id: `deploy_8c77b06a10062c9aebfba9f8e5a7a9d3`

## 平台模拟部署（dev_sim）

```bash
dev_sim deploy create --service pygments-kotlin-companion-multi --artifact sim://artifacts/compile_13634608a95f1cc61aa88f3052ed9e87 --env pygments-kotlin-companion-multi-test --request-id t9-ci-deploy-companion-multi --json
```

- 提交时间: 2026-12-06T18:23:20Z
- 终态时间: 2026-12-06T18:54:27Z
- 平台状态: succeeded（validate/provision/rollout/healthcheck 全部 succeeded）
- deployment: `sim://deployments/deploy_8c77b06a10062c9aebfba9f8e5a7a9d3`
- healthy: true

## 结论

passed：同一候选工件部署到 `pygments-kotlin-companion-multi-test` 成功且就绪（healthy=true）。
