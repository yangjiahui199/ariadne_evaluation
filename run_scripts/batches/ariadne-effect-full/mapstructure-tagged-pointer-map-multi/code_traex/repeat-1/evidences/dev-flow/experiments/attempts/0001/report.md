# AB 0001 — task#9 实验验证（原始源码基线 vs 同一 CI 候选）

- request-id：t9-ab-0001
- task id：ab_bd4382cb08af8e82708b43ce11e2a5c2
- 参数：baseline=sim://artifacts/compile_a8ca294dbaa6578bc13b60d26d883c47（原始源码 fa6d62ac… 单独工件），candidate=sim://artifacts/compile_e153fd8171b7b60c31a80366140e6c14（同一 CI 候选 cb8a7fb5…），metric=mapstructure_plain_struct_decode_p95_ms，env=mapstructure-tagged-pointer-map-multi-ab，traffic_percent=10

## 终态

- status：succeeded（progress 100%，stages 4/4 succeeded）
- finished_at：2026-11-28T03:41:35.643Z（duration_seconds=10458）
- verdict：passed
- 报告标识：sim://experiments/ab_bd4382cb08af8e82708b43ce11e2a5c2
- 阶段：validate → warmup → observe → analyze 全部 succeeded
- 观测：每 5 分钟 metrics 轮询，全程 error_metrics 无错误、无 incident。

## 版本绑定

- 基线工件 ref=fa6d62ac…（原始源码 snapshot，git HEAD 复原，与候选 source cb8a7fb5… 不同）
- 候选工件 ref=cb8a7fb5…（当前 CI source_snapshot，对应 compile_e153fd8171b7b60c31a80366140e6c14）
