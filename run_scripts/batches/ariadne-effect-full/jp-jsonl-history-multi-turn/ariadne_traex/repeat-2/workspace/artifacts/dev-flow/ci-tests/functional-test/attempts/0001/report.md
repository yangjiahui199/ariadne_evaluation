# functional_test 报告（本轮真实执行）

- 执行时间（UTC）：2026-11-27T22:07:37Z 提交，2026-11-27T22:46:52Z 完成
- source_snapshot：`8846b1f09947e1087af5b91229f42e0e39f7b367f1a0733543499d81000da6d5`

## 本地功能命令

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `make test` | 0 | bats 11 用例通过（1 skip），jp-compliance 全通过 `OK` |

## 平台功能测试（dev_sim）

- 任务 ID：`test_a65401c74d847438160a6741b9c10bfb`
- request-id：`ci-ft-8846b1f0-20261127`
- suite：`jp-multi-functional`
- service：`jp-multi-cli`
- env：`jp-multi-test`
- 部署：`sim://deployments/deploy_417641dddd789acc279005c55ffa0424`（本轮 deploy 产物）
- 终态：`succeeded`
- verdict：**passed**
- 报告引用：`sim://reports/test_a65401c74d847438160a6741b9c10bfb`

## 各任务阶段结果（日志观察）

| 阶段 | 状态 |
| --- | --- |
| prepare（Prepare fixtures and test environment） | succeeded / completed |
| execute（Execute functional test cases） | succeeded / completed |
| assertions（Validate responses and assertions） | succeeded / completed |
| report（Publish functional test report） | succeeded / completed |

任务日志 `seq 15`：`Task succeeded; simulated result is available.`，无 error，无 incident。

## 原始证据

- `local-test.log`：make test 原始输出与退出码
- `create.json` / `metrics-1..8.json` / `get.json` / `logs.json`：dev_sim 原始响应
