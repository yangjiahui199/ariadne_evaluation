# compile 报告（attempt 0001 · 完整 CI 编译）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**

## 平台编译任务（dev_sim compile）

| 字段 | 值 |
| --- | --- |
| task_id | `compile_b9856e4299e7dde57b1179fd4b44d8f7` |
| request_id | `jp-ci-20261205-full-compile` |
| repo | `jp` |
| ref（source_snapshot） | `6e41edd81b5a7f37830969b5ed031b636b091d6b44aabeb592e60d55c458c4f9` |
| target | `default` |
| 终态 | `succeeded`（progress 100%，4/4 stages succeeded） |
| artifact | `sim://artifacts/compile_b9856e4299e7dde57b1179fd4b44d8f7` |

阶段：checkout → dependencies → compile → package 全部 `succeeded`；`error=null`，无取消。

## 本地构建（任务要求 `make build`）

| 命令 | 退出码 | 输出 |
| --- | --- | --- |
| `make build`（即 `go build ./...`） | 0 | `go build ./...` |

原始输出：`raw_local_build.log`；平台原始响应：`get_0001.json`、`metrics_0001.json`；轮询记录：`obs/monitoring.jsonl`（round 2..8，每 5 分钟一次，均沿用原 task ID，未重复创建任务）。

## 绑定核验

- `compile create` 的 `ref` 与当前 `source_snapshot` 一致（`6e41edd81b…`）。
- 成功 `get.result.artifact` = `sim://artifacts/compile_b9856e4299e7dde57b1179fd4b44d8f7`，repo/ref/target 与提交一致。
