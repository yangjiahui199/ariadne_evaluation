# AB 实验报告（第 9 轮 AB-only）

## 结论

- 结论：succeeded
- ab_required：true
- ab_action：tested
- verdict：passed（CLI 原始结果 `result.verdict=passed`）

## 变体与参数

| 项 | 值 |
| --- | --- |
| 候选工件 | `sim://artifacts/compile_ff6e9a901d0fc9657f4d26afb7e3b858`（当前 CI 成功产物） |
| 候选 source_snapshot | `f2e86070da493d504734afd20328f4905031d490ee22c255243efaf9cabd0074` |
| 基线工件 | `sim://artifacts/compile_a30ca536b9adf8a3a521414ff0b0ac90`（本 case 给定、未修改的原版 JP） |
| 基线 ref（原版 source snapshot） | `88386a30e1007e6251cd0b22d3f8dd23af33cde689279164431180945a87c354` |
| 指标 | `legacy_query_p95_ms` |
| 环境 | `jp-multi-ab` |
| 流量 | 10% |

## 基线来源核验

- 原版 JP = git HEAD `b6e9a9a Benchmark baseline`（未修改的 jp.go + 未改动的 go.mod/go.sum/Makefile）。
- 原版 jp.go 逐文件 sha256 = `dd352bdd71f797443dcd6b9dcba75ac726cdcebc570276bcd862e99615a0d87b`，与 `artifacts/dev-flow/worktree/baseline.json` 清单一致。
- 基线 source-scope 快照 = `88386a30e1007e6251cd0b22d3f8dd23af33cde689279164431180945a87c354`。
- 用 `dev_sim compile create --repo github.com/jmespath/jp --ref 88386a30...` 独立构建，任务 `compile_a30ca536b9adf8a3a521414ff0b0ac90` succeeded，产出基线工件 `sim://artifacts/compile_a30ca536b9adf8a3a521414ff0b0ac90`（独立记录于 `baseline-compile/`，未覆盖候选 CI）。

## 实验执行

- 任务 ID：`ab_36f2f21130be9255897e26e4458f9beb`
- request-id：`ab-r9-20261205T181836Z`
- 实验标识：`sim://experiments/ab_36f2f21130be9255897e26e4458f9beb`
- 阶段：validate → warmup → observe → analyze，全部 succeeded。
- 终态：succeeded，`result.verdict=passed`。

## 门禁

六项 AB 检查（ci_current / variants_valid / environment_valid / experiment_passed / metric_contract / provenance）与三项前置（prepare / requirement_plan / implement）全部通过，详见 `gate.json`。

任务只要求“通过判定”，按 CLI 原始 verdict 核验；无数值收益门槛，未从通过状态推断任何数值收益、样本量或显著性。
