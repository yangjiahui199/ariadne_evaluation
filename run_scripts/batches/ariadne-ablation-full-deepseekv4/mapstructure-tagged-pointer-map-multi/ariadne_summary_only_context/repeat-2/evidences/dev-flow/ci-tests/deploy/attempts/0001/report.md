# 部署报告（deploy / attempt 0001）

## 结论

**passed** — dev_sim deploy 任务 `deploy_04d3f39aa800964da52b95af74a6eabe` 终态 succeeded，`healthy=true`。

## 平台任务

| 字段 | 值 |
| --- | --- |
| task_id | `deploy_04d3f39aa800964da52b95af74a6eabe` |
| request_id | `mapstructure-ci-deploy-3cccec23` |
| service | `github.com/mitchellh/mapstructure` |
| artifact | `sim://artifacts/compile_3cccec23d1f0d4c21c90d3b78c138f46` |
| env | `ci` |
| 终态 | `succeeded`（4/4 阶段成功） |
| deployment | `sim://deployments/deploy_04d3f39aa800964da52b95af74a6eabe` |
| healthy | `true` |

阶段：validate → provision → rollout → healthcheck 全部 succeeded。

## 核验

- 使用本轮 compile 阶段产出的有效 artifact。
- service/env 与提交一致；`get.result.healthy=true`。
- 监控：create（13:57:08Z queued）→ 每 ~5 分钟 metrics（0001–0006，无 error/incident）→ 14:23:25Z succeeded。
