# AB 实验报告（attempt 0001）

- 实验 task ID：`ab_972c1a4e03ec4e0c282c924155e0d9e9`
- request-id：`ab-validate-fa6d62ac-b60fbd5f-20261128T010640Z`
- 基线 artifact：`sim://artifacts/compile_b43ae61c60337e56e371a572b14144e5`（原始源码快照 fa6d62ac… 单独编译）
- 候选 artifact：`sim://artifacts/compile_7da9a746c451ba45742d5961c1f27e32`（当前 CI 候选，source_snapshot b60fbd5f…）
- metric：`mapstructure_plain_struct_decode_p95_ms`
- env：`mapstructure-tagged-pointer-map-multi-ab`
- traffic-percent：10
- 终态：`succeeded`，`result.verdict=passed`
- 原始报告引用：`sim://experiments/ab_972c1a4e03ec4e0c282c924155e0d9e9`

阶段：validate / warmup / observe / analyze 全部 succeeded。无 error_metrics 故障，无 incident。
