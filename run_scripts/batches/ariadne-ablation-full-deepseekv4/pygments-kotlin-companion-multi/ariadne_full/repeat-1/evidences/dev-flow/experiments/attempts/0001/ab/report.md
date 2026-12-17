# AB 实验报告：pygments-kotlin-companion-multi

- node: `dev_flow_ablation/ab_validate`
- attempt: `0001`
- 结论: `succeeded`（真实 dev_sim ab 任务达到 status=succeeded、result.verdict=passed）

## 候选与基线

| 项 | 值 |
| --- | --- |
| source_snapshot（候选） | `1ba1fb479208a4baba31a6d0dbdc4b9f75145bca4324660dc548bdee13ae5882` |
| candidate 工件 | `sim://artifacts/compile_b2e03230bb9bbfc772320a64686771ad`（当前 CI 产物） |
| baseline 工件 | `sim://artifacts/compile_093f7479dbe76d6c5228517875abdfbf`（原始源码单独工件） |
| baseline 源码 ref | `e01b2ab2fce5fccf1356bae366105c5fd7ada16bc518596f4cb316c9541e900e`（git HEAD 原始 jvm.py） |

## 实验参数

- metric: `pygments_existing_kotlin_lex_p95_ms`
- env: `pygments-kotlin-companion-multi-ab`
- traffic_percent: `10`
- baseline ≠ candidate（ref 与 artifact 均不同）

## 任务

- baseline 编译任务: `compile_093f7479dbe76d6c5228517875abdfbf`（request-id `ab-baseline-compile-20261206T115913Z-0001`）→ succeeded
- AB 实验任务: `ab_f7f2f90c43ab76a232754db18cd24025`（request-id `ab-experiment-20261206T123236Z-0001`）→ succeeded
- 实验标识: `sim://experiments/ab_f7f2f90c43ab76a232754db18cd24025`

## 阶段

validate → warmup → observe → analyze，四阶段全部 succeeded；`result.verdict=passed`。

## 门禁

六项门禁（ci_current / variants_valid / environment_valid / experiment_passed / metric_contract / provenance）与三项前置（prepare / requirement_plan / implementation）全部 passed。

原始提交/观测/结果证据见 `attempts/0001/`（baseline-compile 与 ab 子目录下的 create/get/logs/metrics）。
