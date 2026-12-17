# AB 实验报告（ab_validate）

- plan_id: `semver-index-protocol-multi`
- 实验标识: `sim://experiments/ab_7987650ca8a0a9c6e7ed713f5439c0e6`
- task_id: `ab_7987650ca8a0a9c6e7ed713f5439c0e6`
- request_id: `ab0001-experiment-20261206T124641Z`
- 指标: `semver_existing_version_access_p95_ms`
- 环境: `semver-index-protocol-multi-ab`
- 流量: 10%
- baseline: `sim://artifacts/compile_dd32740bb7b093b4586abe87a1ff7ca9`（给定原始源码单独工件）
- candidate: `sim://artifacts/compile_fb10ebed0970a5144ce5933bb13b74d2`（当前 CI 成功候选）
- 终态: `succeeded`，`result.verdict=passed`
- 阶段: validate/warmup/observe/analyze 全部 succeeded，无 error/incident

原始结果见 `get_final.json`，日志见 `logs.json`。
