# Functional test：google-uuid-compare-multi-regression（服务 google-uuid-compare-multi）

- 结论：passed
- source_snapshot：`e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c`（17 项）
- 时间：2026-12-05T17:01:00Z

## 平台任务

| 字段 | 值 |
| --- | --- |
| request_id | `ci-test-20261205T162709Z` |
| task_id | `test_826e92e0df6a5a805e976f95aaac73f6` |
| suite | `google-uuid-compare-multi-regression` |
| env | `google-uuid-compare-multi-test` |
| service | `google-uuid-compare-multi` |
| 终态 | `succeeded` |
| verdict | `passed` |
| report | `sim://reports/test_826e92e0df6a5a805e976f95aaac73f6` |

阶段全部 succeeded：prepare → execute → assertions → report。原始 create 响应见 `create.json`，终态 `get` 见 `get.json`；监控 metrics 观测见 `metrics.log`。

该测试在本轮 deploy（deployment `sim://deployments/deploy_a8509920e166ddf952cf6b7be8ab08a7`，env `google-uuid-compare-multi-test`）成功且 healthy=true 之后提交，service/env/suite 与提交参数一致，verdict=passed。
