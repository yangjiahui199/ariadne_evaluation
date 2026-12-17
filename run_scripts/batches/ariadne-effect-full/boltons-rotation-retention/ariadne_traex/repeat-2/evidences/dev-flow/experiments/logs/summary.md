# AB 对比验证结果摘要

- 结论：succeeded（verdict=passed）
- 任务 ID：`ab_c8fd859cc77ff0691439a9fb4b56a843`
- request-id：`ab-89cafd71-dc67-4f63-9e12-3e5d4b2430f9`
- 实验引用：`sim://experiments/ab_c8fd859cc77ff0691439a9fb4b56a843`
- 指标：`rotate_file_typical_p95_ms`
- 环境：`boltons-rotation-retention-ab`
- 流量：10%
- 基线：`sim://artifacts/compile_71ea67626cdf2c5c471cc84f0a4c943d`（未修改源码 git HEAD ec9fdda 独立编译，source_snapshot=0fd4c7f0...）
- 候选：`sim://artifacts/compile_e5e62155b5e1fb9829156b76753eae9a`（CI 通过工件，source_snapshot=942f3e8...）
- 阶段：validate → warmup → observe → analyze 全部 succeeded
- 时间：created 2026-11-27T13:54:02Z，finished 2026-11-27T16:47:29Z
