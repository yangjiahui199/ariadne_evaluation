# AB 实验监控日志（boltons-rotation-retention）

- Node：dev_flow_ablation/ab_validate
- 候选 CI：`artifacts/dev-flow/ci-tests/ci.json`（succeeded）
- 候选工件：`sim://artifacts/compile_2255cc0560af5f4820a193a038ad807f`（ref=`43bc20eb…`，修改后源码）
- 指标：`rotate_file_typical_p95_ms`；环境：`boltons-rotation-retention-ab`；流量：10%
- 基线来源：本 case 给定未修改源码（git HEAD `a56eb94`），源码快照 `5627edf8a325e9b3feef4a016b805bb45691d32a6ca2941ab9ccebf8435ec95b`
- 历史实验：`artifacts/dev-flow/experiments/` 无匹配记录 → 新建实验（不复用）

## 基线编译（dev_sim compile，独立记录）

- request_id：`ab-baseline-compile-20261204T104225Z`
- task_id：`compile_7d7297546f5de6cf155da06a9a4b4c0e`
- 创建时间：2026-12-04T10:42:42.765Z；预计结束：2026-12-04T11:31:55.765Z（2953s）

### 观测

| 时间(UTC) | 状态 | 进度% | 错误 | 判断 |
| --- | --- | --- | --- | --- |
| 10:42:49 | queued | 0.23 | 0 / incident=null | 正常排队，继续观察 |
| 11:31:55 | succeeded | 100 | 0 | 基线编译成功，artifact=sim://artifacts/compile_7d7297546f5de6cf155da06a9a4b4c0e |

## AB 实验（dev_sim ab）

- request_id：`ab-experiment-20261204T113220Z`
- task_id：`ab_3dfbb34c7c2d7123b39c44999d05ad5b`
- baseline：`sim://artifacts/compile_7d7297546f5de6cf155da06a9a4b4c0e`（未修改源码）
- candidate：`sim://artifacts/compile_2255cc0560af5f4820a193a038ad807f`（CI 工件）
- metric=rotate_file_typical_p95_ms, env=boltons-rotation-retention-ab, traffic=10%
- 创建时间：2026-12-04T11:32:25.531Z；预计结束：2026-12-04T14:43:48.531Z（11483s）

### 观测
| 时间(UTC) | 状态 | 进度% | 错误 | 判断 |
| --- | --- | --- | --- | --- |
| 11:32:32 | queued | 0.05 | 0 / incident=null | 正常排队，继续观察 |
| 14:43:48 | succeeded | 100 | 0 | AB 成功终态；get.result.verdict=passed |

### 结论
- CLI `get`：status=succeeded，result.verdict=passed。
- report：sim://experiments/ab_3dfbb34c7c2d7123b39c44999d05ad5b。
- 全流程无错误/incident，无自愈动作。
