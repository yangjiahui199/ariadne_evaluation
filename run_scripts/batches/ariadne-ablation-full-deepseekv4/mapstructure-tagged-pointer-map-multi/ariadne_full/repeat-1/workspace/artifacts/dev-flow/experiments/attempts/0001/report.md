# AB 对照实验报告（attempt 0001）

## 结论

AB 对照实验取得**成功终态**：`dev_sim ab get` 返回 `status=succeeded`、`result.verdict=passed`，四阶段 validate / warmup / observe / analyze 全部 succeeded。仅完成 AB 验证阶段，未执行 CD 发布。

## 实验参数

- metric：`mapstructure_plain_struct_decode_p95_ms`
- env：`mapstructure-tagged-pointer-map-multi-ab`
- traffic_percent：`10`
- baseline：`sim://artifacts/compile_0d297f4a3d12f90a4efb108c3f475686`（给定原始源码 git HEAD `38f3a777d1f8ee782e4f3583233a02c75bced722` 的单独工件）
- candidate：`sim://artifacts/compile_bb1073cbd0294e301fb899037406207b`（本轮 CI 候选工件）
- request-id：`mapstructure-ab-0001`
- task ID：`ab_939c3569707a1bfaf9df04655e4d3578`
- experiment_ref：`sim://experiments/ab_939c3569707a1bfaf9df04655e4d3578`

## 基线工件构建

- 原始源码 source-scope 快照（mapstructure.go / decode_hooks.go / error.go / go.mod，git HEAD 38f3a777）：
  `fa6d62ac9173622b3955eb5e1ae0b6a57efd69802a32b4e8c095b928413f80e3`
- `dev_sim compile create --repo github.com/mitchellh/mapstructure --ref fa6d62ac... --target default`：
  - request-id：`mapstructure-ab-baseline-compile-0001`
  - task ID：`compile_0d297f4a3d12f90a4efb108c3f475686`
  - 终态：`succeeded`（checkout/dependencies/compile/package 全部 succeeded）
  - 产物：`sim://artifacts/compile_0d297f4a3d12f90a4efb108c3f475686`
- 与候选工件不同：candidate=`sim://artifacts/compile_bb1073cbd0294e301fb899037406207b`。

## 监控过程

- 首次 `metrics`（2026-12-05T19:19:20Z）：queued，0 错误。
- 周期查询（约 5 分钟一次，单次 sleep 均未超过 20 分钟）：progress 从 0.1% 线性推进到 100%，error_count 全程为 0，incident 全程为 null。
- 阶段完成时间：validate 20:07:48Z → warmup 20:47:58Z → observe 21:28:09Z → analyze 22:08:20Z。
- 终态核验（2026-12-05T22:09:37Z）：`status=succeeded`，`result.verdict=passed`。

## 证据

- 提交：`attempts/0001/ab-create.json`
- 终态：`attempts/0001/ab-get.json`
- 日志：`attempts/0001/ab-logs.json`
- 观测：`attempts/0001/ab-metrics-0001.json` … `ab-metrics-0032.json`（共 32 次）
- 基线构建：`attempts/0001/baseline-compile/{create,get,metrics-*}.json`

## 门禁

六项实验检查 + 三个前置检查全部 passed，详见 `artifacts/dev-flow/experiments/gate.json`。
