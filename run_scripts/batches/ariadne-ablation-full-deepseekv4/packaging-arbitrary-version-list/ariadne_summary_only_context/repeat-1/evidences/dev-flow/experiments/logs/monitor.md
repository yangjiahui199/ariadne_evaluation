# AB 监控记录（dev_flow_ablation/ab_validate）

- node: ab_validate
- ab_required: true
- ab_action: tested

## 前置与复用判定

- 无已有 experiments 目录、`dev_sim ab list` 返回 total=0，不存在可复用实验；需实际执行。
- CI 有效：ci-tests 成功，候选工件 sim://artifacts/compile_fc289a11c38f668294cab7d365fd098b 绑定 source_snapshot 8b7f6889...；复算当前 source/test/review 快照与 CI 记录一致。
- baseline：以未修改上游源码（git HEAD 23ad2280）独立编译。unmodified src/packaging snapshot=fe796415f5e1c9b8aec58b8ea9a752ae941d95e0cc97e40e9ef46a6b1c30da5a。

## 基线编译

- task-id：compile_5500a813b83fe42e4b74561a2dd5cc2f
- request-id：ab-baseline-compile-pypa-packaging-fe796415-1796525956
- repo=pypa/packaging, ref=fe796415..., target=default
- 终态：03:47:57Z succeeded；artifact=sim://artifacts/compile_5500a813b83fe42e4b74561a2dd5cc2f

## AB 实验

- task-id：ab_682338bd9918ee261b7a71fdc7757897
- request-id：ab-arbitrary-version-list-1796528910
- 参数：baseline=sim://artifacts/compile_5500a813b83fe42e4b74561a2dd5cc2f, candidate=sim://artifacts/compile_fc289a11c38f668294cab7d365fd098b, metric=requirement_plain_parse_p95_ms, env=packaging-arbitrary-version-list-ab, traffic_percent=10
- 终态：07:38:55Z succeeded；result.verdict=passed；report=sim://experiments/ab_682338bd9918ee261b7a71fdc7757897

## 监控过程

- 每 5 分钟由 Agent 单次查询 metrics，逐轮分析，全程无 error_metrics 故障、无 incident、无需取消或重试。
- 监控轮次与原始 metrics 见 artifacts/dev-flow/experiments/attempts/0001/metrics.jsonl（45 轮）与 baseline-compile/attempts/0001/metrics.jsonl（10 轮）。
