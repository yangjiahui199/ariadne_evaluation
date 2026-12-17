# deploy 报告（dev_sim 模拟部署，attempt 0001）

- 阶段：deploy（REQ-9 完整 CI：用本轮 compile 有效 artifact 部署到 fatih-color-writer-count-multi-test，服务 fatih-color-writer-count-multi，须 healthy=true）
- 提交参数：`service=fatih-color-writer-count-multi`、`artifact=sim://artifacts/compile_8970bd841ac26ab1f2eb3ec08bd10712`（本轮 compile 产物）、`env=fatih-color-writer-count-multi-test`
- 请求身份 request-id：`deploy-9c28a5ed-20261205T1109Z`（`request-id.txt`）
- 任务 ID：`deploy_2a1c5bde4183b77da421a2f32526ef40`
- 创建响应：`artifacts/dev-flow/ci-tests/deploy/attempts/0001/create.json`（初始 `status=queued`、`simulated=true`、`reused=false`）
- 监控记录：`artifacts/dev-flow/ci-tests/deploy/attempts/0001/monitoring.jsonl`（每 5 分钟一次 metrics 原始观测）
- 终态查询：`artifacts/dev-flow/ci-tests/deploy/attempts/0001/get.json`

## 终态（succeeded，healthy=true）

- `status=succeeded`、`progress_percent=100`、四阶段（validate → provision → rollout → healthcheck）全部 `succeeded`、`error=null`、`error_metrics.error_count=0`、无 `incident`。
- 结果：`deployment=sim://deployments/deploy_2a1c5bde4183b77da421a2f32526ef40`、`service=fatih-color-writer-count-multi`、`artifact=sim://artifacts/compile_8970bd841ac26ab1f2eb3ec08bd10712`、`env=fatih-color-writer-count-multi-test`、`healthy=true`。

## 参数一致性核对（通过）

- service、artifact、env 与提交参数完全一致；artifact 为 compile 阶段返回的同一候选工件 `sim://artifacts/compile_8970bd841ac26ab1f2eb3ec08bd10712`；`healthy=true` 满足 deploy 门禁。

## 结论

deploy **通过**。同一候选工件已成功部署到服务 `fatih-color-writer-count-multi`、环境 `fatih-color-writer-count-multi-test`，`healthy=true`，可用于功能回归。
