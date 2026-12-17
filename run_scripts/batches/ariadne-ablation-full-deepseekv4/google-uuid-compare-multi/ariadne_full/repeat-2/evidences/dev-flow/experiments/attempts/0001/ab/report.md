# AB 实验报告（attempt 0001）

## 提交参数

- baseline：`sim://artifacts/compile_decd8ec16798aacf8bf6f03ff004a9db`（给定原始源码独立工件，ref=原始源码快照 `453cc99ab8a46b28e9c71f7bfb86d6c7cf6f4cbd93f7ec5956121678fda32300`，无 Compare）
- candidate：`sim://artifacts/compile_7d77823eb06e4bf681461e9544363d5f`（当前 CI 成功候选工件，ref=`67ec55c26ab352da04cc3d6e3907ffc1da1d0267211d9352269fb78c1bce637d`，含 Compare）
- metric：`uuid_existing_parse_p95_ms`
- env：`google-uuid-compare-multi-ab`
- traffic-percent：`10`
- request-id：`ab-google-uuid-compare-0001`
- task id：`ab_8a44966612f6d5af44865723dcf60bfa`

## 终态

- 状态：`succeeded`，进度 `100%`
- 阶段 validate / warmup / observe / analyze 全部 `succeeded`
- `result.verdict`：`passed`
- `result.report`：`sim://experiments/ab_8a44966612f6d5af44865723dcf60bfa`
- error：`null`

## 监控

每 5 分钟周期查询 `dev_sim ab metrics`（0001..0047），error_count 始终为 0、failed_stage_count 为 0、incident 始终为 null；终态以 `dev_sim ab get` 核验为 succeeded 且 `result.verdict=passed`，原始响应与日志已落盘。

## 结论

**AB: passed**（baseline 原始源码工件 vs candidate 当前 CI 工件，verdict=passed）。
