# Deploy：google-uuid-compare-multi（env=google-uuid-compare-multi-test）

- 结论：passed
- source_snapshot：`e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c`（17 项）
- 时间：2026-12-05T16:26:45Z

## 平台任务

| 字段 | 值 |
| --- | --- |
| request_id | `ci-deploy-20261205T160417Z` |
| task_id | `deploy_a8509920e166ddf952cf6b7be8ab08a7` |
| service | `google-uuid-compare-multi` |
| artifact | `sim://artifacts/compile_c7300ed4fc33933f5388d1421dc5aa6e` |
| env | `google-uuid-compare-multi-test` |
| 终态 | `succeeded` |
| deployment | `sim://deployments/deploy_a8509920e166ddf952cf6b7be8ab08a7` |
| healthy | `true` |

阶段全部 succeeded：validate → provision → rollout → healthcheck。原始 create 响应见 `create.json`，终态 `get` 见 `get.json`；监控 metrics 观测见 `metrics.log`。

artifact 与本轮 compile 成功结果一致，service/env 与提交参数一致，healthy=true。
