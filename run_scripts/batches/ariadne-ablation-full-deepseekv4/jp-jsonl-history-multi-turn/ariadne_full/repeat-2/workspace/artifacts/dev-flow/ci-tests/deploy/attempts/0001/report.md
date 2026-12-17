# deploy 报告（attempt 0001 · 部署到 jp-multi-test）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**

## 平台部署任务（dev_sim deploy）

| 字段 | 值 |
| --- | --- |
| task_id | `deploy_b2da480dee1b28169318707560ba4719` |
| request_id | `jp-ci-20261205-full-deploy` |
| service | `jp-multi-cli` |
| artifact | `sim://artifacts/compile_b9856e4299e7dde57b1179fd4b44d8f7` |
| env | `jp-multi-test` |
| 终态 | `succeeded`（progress 100%，4/4 stages succeeded） |
| deployment | `sim://deployments/deploy_b2da480dee1b28169318707560ba4719` |
| healthy | `true` |

阶段：validate → provision → rollout → healthcheck 全部 `succeeded`；`error=null`，无取消。

## 绑定核验

- 部署使用的 artifact 与 compile 成功返回的 `get.result.artifact` 一致（`sim://artifacts/compile_b9856e4299e7dde57b1179fd4b44d8f7`）。
- 成功 `get.result` 的 service=`jp-multi-cli`、env=`jp-multi-test`、artifact 与提交一致，`healthy=true`。

原始响应：`create_0001.json`、`get_0001.json`、`metrics_0001.json`；轮询记录：`obs/monitoring.jsonl`（round 2..8，沿用原 task ID）。
