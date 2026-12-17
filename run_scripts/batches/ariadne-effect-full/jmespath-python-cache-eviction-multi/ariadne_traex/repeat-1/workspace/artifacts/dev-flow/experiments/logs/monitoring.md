# AB 验证监控记录（dev_flow/ab_validate）

## 结论

- AB 实验 `ab_bd4382cb08af8e82708b43ce11e2a5c2` 终态 **succeeded**，`result.verdict=passed`。
- 基线构建 `compile_a8ca294dbaa6578bc13b60d26d883c47` 终态 **succeeded**，artifact=`sim://artifacts/compile_a8ca294dbaa6578bc13b60d26d883c47`。

## 基线构建（baseline compile）

- request_id：`t9-ab-baseline-compile-0001`
- 参数：repo=jmespath-python-cache-eviction-multi，ref=a9c1d5ed…（原始源码 source snapshot），target=jmespath/jmespath.py
- 创建：2026-11-28T00:31:47.771Z（queued）→ 终态 2026-11-28T01:04:30.771Z（succeeded）
- 观测轮次：metrics-1..metrics-final（约每 5 分钟一次），全程 error_count=0、incident=null
- 原始证据：`artifacts/dev-flow/experiments/baseline-compile/attempts/0001/`

## AB 实验（ab）

- request_id：`t9-ab-0001`，task_id：`ab_bd4382cb08af8e82708b43ce11e2a5c2`
- 参数：baseline=sim://artifacts/compile_a8ca294dbaa6578bc13b60d26d883c47，candidate=sim://artifacts/compile_e153fd8171b7b60c31a80366140e6c14，metric=jmespath_existing_parse_hit_p95_ms，env=jmespath-python-cache-eviction-multi-ab，traffic_percent=10
- 创建：2026-11-28T01:05:20.239Z（queued）→ 终态 2026-11-28T04:43:04.239Z（succeeded，verdict=passed）
- 阶段：validate → warmup → observe → analyze，全部 succeeded
- 观测轮次：metrics-1..metrics-43 + metrics-final（每约 5 分钟一次，无单次超过 20 分钟 sleep），全程 error_count=0、incident=null
- 原始证据：`artifacts/dev-flow/experiments/attempts/0001/`（create/get-final/logs/metrics-*）

## 监控方式说明

- 提交/接手后立即单次查询 metrics；随后每约 5 分钟对同一 task ID 重新查询一次 metrics，由 Agent 逐轮分析，无后台脚本、无定时命令代查、无单次超过 20 分钟（1200 秒）的 sleep。
- 全程仅使用 dev_sim 模拟平台；未推送上游、未访问真实发布服务、未等待人工批准。
- 本节点仅提交并观测 AB 至成功终态，未执行 CD 发布。
