# ab_validate 执行记录

## 结论

succeeded — AB 对照实验达到终态，verdict=passed。

## 任务

以未修改的原版 JP 为基线，对比本次候选旧模式（非 --jsonl）查询性能；指标 legacy_query_p95_ms、环境 jp-benchmark、流量 10%。

## 复用判断

- `artifacts/dev-flow/ci-tests/`：存在当前成功 CI（candidate artifact=sim://artifacts/compile_15c500e021b7d51e002a1f6f0aea247a，source_snapshot=17aa96e6…cd96957）。
- `artifacts/dev-flow/experiments/`：初始不存在，dev_sim `ab list` 为空，无符合当前候选与参数的已通过实验可复用。
- 结论：不复用，直接创建并跟进实验。

## 前置门禁

prepare / requirement_plan / implement / ci_test 四项前置均通过（installation.json、plan.json、implementation.json、ci.json）。

## 基线构建

- 无已存基线工件；从 git HEAD（4c6e69b Benchmark baseline）计算未修改原版 JP 的 source_snapshot=f6d104f0…df94a（jp.go、go.mod、go.sum、Makefile、scripts，9 项）。
- dev_sim compile 构建基线：task_id=compile_ca369404902a6499a1b2c2a897b00a19，succeeded，artifact=sim://artifacts/compile_ca369404902a6499a1b2c2a897b00a19。

## 实验

- `dev_sim ab create`：baseline=sim://artifacts/compile_ca369404902a6499a1b2c2a897b00a19，candidate=sim://artifacts/compile_15c500e021b7d51e002a1f6f0aea247a，metric=legacy_query_p95_ms，env=jp-benchmark，traffic_percent=10。
- task_id=ab_5ae091fc08990df893720a22563bdb08，request_id=ab-validate-0001-17aa96e6。
- 每 5 分钟由 Agent 查询 metrics 一次（metrics-0001..0031），全程无 error_metrics 故障、无 incident。
- 终态：status=succeeded，result.verdict=passed。

## 自愈

无。全程无需取消、重试或重建任务。

## 后续

仅完成本阶段实验执行与结果落盘，不进入 cd_release。
