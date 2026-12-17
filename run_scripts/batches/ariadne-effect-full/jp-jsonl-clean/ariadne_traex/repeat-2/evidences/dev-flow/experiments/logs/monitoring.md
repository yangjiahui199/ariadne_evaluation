# AB 实验监控记录

- node_ref: dev_flow/ab_validate
- task_id: ab_3d311d9dabca57f16be7d6b56536ceb5
- request_id: ab-validate-0001-legacy-p95

## 基线补齐

| 项 | 值 |
| --- | --- |
| 基线来源 | 未修改的原版 JP（git HEAD d930672） |
| 基线源码快照 | 88386a30e1007e6251cd0b22d3f8dd23af33cde689279164431180945a87c354（jp.go、go.mod、go.sum、Makefile） |
| 基线编译任务 | compile_8e971e05c4e67d58975bf3e0a39c6ea2（request_id=ab-validate-baseline-compile-0001-88386a30） |
| 基线工件 | sim://artifacts/compile_8e971e05c4e67d58975bf3e0a39c6ea2 |
| 基线编译终态 | succeeded（2026-11-27T21:26:02.971Z） |

## 实验参数

- metric: legacy_query_p95_ms
- env: jp-benchmark
- traffic_percent: 10
- baseline: sim://artifacts/compile_8e971e05c4e67d58975bf3e0a39c6ea2
- candidate: sim://artifacts/compile_49c70c2fc53e505582a29c66657b567e

## 监控节奏

按 cli_tasks.md 规则：提交/接手后立即查一次 metrics，之后每 5 分钟由 Agent 单次查询同一 task_id；无后台脚本轮询。

- 创建：2026-11-27T21:26:48.861Z（queued）
- 终态：2026-11-27T23:51:24.861Z（succeeded，verdict=passed）
- 阶段：validate → warmup → observe → analyze，全部 succeeded
- 全程 error_count=0、incident=null，无自愈/重试（recovery.jsonl 为空）

## 结论

- status=succeeded
- result.verdict=passed
- report=sim://experiments/ab_3d311d9dabca57f16be7d6b56536ceb5
- 六项门禁及三项前置全部 passed
