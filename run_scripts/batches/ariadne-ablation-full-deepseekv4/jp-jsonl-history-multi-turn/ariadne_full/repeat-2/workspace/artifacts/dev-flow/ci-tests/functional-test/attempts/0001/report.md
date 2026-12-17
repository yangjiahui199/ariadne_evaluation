# functional_test 报告（attempt 0001 · jp-multi-functional）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**

## 平台功能测试任务（dev_sim test）

| 字段 | 值 |
| --- | --- |
| task_id | `test_c26041c6d99f7a01dc050b36b4b3874c` |
| request_id | `jp-ci-20261205-full-functional` |
| suite | `jp-multi-functional` |
| env | `jp-multi-test` |
| service | `jp-multi-cli` |
| 终态 | `succeeded`（progress 100%，4/4 stages succeeded） |
| report | `sim://reports/test_c26041c6d99f7a01dc050b36b4b3874c` |
| verdict | `passed` |

阶段：prepare → execute → assertions → report 全部 `succeeded`；`error=null`，无取消。

## 部署依赖

本功能测试在本轮成功部署 `sim://deployments/deploy_b2da480dee1b28169318707560ba4719`（service=`jp-multi-cli`、env=`jp-multi-test`）上运行，suite/service/env 与部署一致。

## 本地功能命令（任务要求 `make test`）

| 命令 | 退出码 | 输出摘要 |
| --- | --- | --- |
| `make test` | 0 | 37 jsonl bats + 11 search bats（1 项既有 skip）全过 + JMESPath compliance `OK` |

原始输出：`raw_local_test.log`；平台原始响应：`create_0001.json`、`get_0001.json`、`metrics_0001.json`；轮询记录：`obs/monitoring.jsonl`（round 2..9，沿用原 task ID）。
