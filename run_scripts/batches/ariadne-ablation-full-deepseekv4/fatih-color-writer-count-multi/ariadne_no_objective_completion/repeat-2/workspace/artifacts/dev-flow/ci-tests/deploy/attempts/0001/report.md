# deploy — 完整 CI 轮（fatih-color-writer-count-multi-test 部署）

## 任务

```
dev_sim deploy create --service fatih-color-writer-count-multi \
  --artifact sim://artifacts/compile_ba63f591a88ba9e7055180c8c946137f \
  --env fatih-color-writer-count-multi-test
```

## 结果

- task id：`deploy_89bde37c71cf5f179774820542e78f19`
- request-id：`ci-deploy-fatih-color-20261205T102639Z`
- service/env/artifact：`fatih-color-writer-count-multi` / `fatih-color-writer-count-multi-test` / `sim://artifacts/compile_ba63f591a88ba9e7055180c8c946137f`
- 终态：`succeeded`（4/4 阶段 validate → provision → rollout → healthcheck 全部 succeeded）
- deployment：`sim://deployments/deploy_89bde37c71cf5f179774820542e78f19`
- `healthy=true`
- 原始响应：`create.json`、`get.json`；监控轮次见 `logs/deploy-monitor.jsonl`（无 incident、无 error）。

## 结论

部署 `succeeded`，service/env/artifact 与提交一致且 `healthy=true`。deploy 阶段通过。
