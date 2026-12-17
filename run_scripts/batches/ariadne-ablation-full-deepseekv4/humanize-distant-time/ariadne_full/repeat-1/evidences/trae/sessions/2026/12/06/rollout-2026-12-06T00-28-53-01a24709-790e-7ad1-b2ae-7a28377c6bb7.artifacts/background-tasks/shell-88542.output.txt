# AB 实验监控日志（ab_validate）

- 基线编译：`dev_sim compile create --repo python-humanize/humanize --ref c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed --target default`
  - task_id: compile_3e7ca1e31eb797633954e5e93f4bd8fa
  - request_id: ab-baseline-compile-0001-20261205T120801Z
  - 提交 12:08:09Z，终态 succeeded 12:46:36Z，artifact `sim://artifacts/compile_3e7ca1e31eb797633954e5e93f4bd8fa`
  - 每 5 分钟查询一次 metrics（metrics.0001~0009），无错误、无 incident。
- AB 实验：`dev_sim ab create --baseline sim://artifacts/compile_3e7ca1e31eb797633954e5e93f4bd8fa --candidate sim://artifacts/compile_907f6a760481162f7ad5cec0cb438d3d --metric naturaltime_short_delta_p95_ms --env humanize-distant-time-ab --traffic-percent 10`
  - task_id: ab_82da3567369b06d04502290adcb62320
  - request_id: ab-test-0001-20261205T120801Z
  - 提交 12:47:06Z，终态 succeeded 16:24:10Z，verdict=passed
  - 阶段 validate→warmup→observe→analyze 全部 succeeded
  - 每 5 分钟查询一次 metrics（metrics.0001~0043），无错误、无 incident，未取消、未重建。
- 门禁：ci_current / variants_valid / environment_valid / experiment_passed / metric_contract / provenance / prepare_passed / requirement_plan_current / implementation_current 全部 passed。
- 复用：ab list 为空，无与当前候选及参数匹配的既有实验，本次为新实验（ab_action=tested）。
