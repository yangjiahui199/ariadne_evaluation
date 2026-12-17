# deploy 报告（attempt 0001）

- 阶段：deploy
- 结论：passed
- task ID：`deploy_9cad4a5c9dae7e0e22156295c7ae0e83`
- request-id：`ci-deploy-26a91cb8-0001`
- source 快照：`26a91cb8973429fced9fbe55f4079e2538ff23f1ee94bb1ce33e571253652929`
- 检查时间：2026-12-05T18:33:00Z

## 1. 提交参数

```bash
dev_sim deploy create \
  --service jp-multi-cli \
  --artifact sim://artifacts/compile_4b51adb2ce15e6a89c0cd0825694e43b \
  --env jp-multi-test \
  --request-id ci-deploy-26a91cb8-0001 --json
```

- `--artifact` 使用本轮 compile 成功产物（sim://artifacts/compile_4b51adb2ce15e6a89c0cd0825694e43b），
  与 compile 阶段一致，未复用旧工件。
- `--env` 为任务要求的 `jp-multi-test`，`--service` 为 `jp-multi-cli`。

创建返回：`status=queued`，`estimated_finish_at=2026-12-05T18:32:02.947Z`，
`duration_seconds=1272`，`reused=false`。

## 2. 监控与终态

- 提交后立即单次 `metrics`，随后每 5 分钟查询一次（metrics_0002..metrics_0005），共 5 次观测。
- 全程 `error_count=0`、`failed_stage_count=0`、`incident=null`，无严重故障。
- 最终 `status`：`succeeded`。

`get` 终态：

- `status`: succeeded
- `started_at`: 2026-12-05T18:11:54.547Z
- `finished_at`: 2026-12-05T18:32:02.947Z
- 四个子阶段 validate/provision/rollout/healthcheck 全部 succeeded
- `result.deployment`: `sim://deployments/deploy_9cad4a5c9dae7e0e22156295c7ae0e83`
- `result.service`: `jp-multi-cli`
- `result.artifact`: `sim://artifacts/compile_4b51adb2ce15e6a89c0cd0825694e43b`
- `result.env`: `jp-multi-test`
- `result.healthy`: `true`

## 3. 绑定核验

- 部署工件 == compile 阶段 artifact（sim://artifacts/compile_4b51adb2ce15e6a89c0cd0825694e43b）✅
- service/env 与提交参数一致（jp-multi-cli / jp-multi-test）✅
- `healthy=true`（就绪）✅

## 4. 结论

候选工件已成功部署到 jp-multi-test 环境并就绪（healthy=true），部署标识
`sim://deployments/deploy_9cad4a5c9dae7e0e22156295c7ae0e83` 已记录。deploy 阶段通过。
