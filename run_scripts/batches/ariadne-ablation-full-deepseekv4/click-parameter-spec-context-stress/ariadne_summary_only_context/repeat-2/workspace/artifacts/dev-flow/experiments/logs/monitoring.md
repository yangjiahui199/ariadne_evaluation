# AB 监控记录

实验任务 `ab_379bdf26becf5f5a8b8e32d1f45a6a0c`，request_id `ab-param-spec-click-1796463978`。
参数：baseline=sim://artifacts/compile_9d548379ae7274e9d55891ac745372ff，candidate=sim://artifacts/compile_a22387bc1c43d8ef5f4dcf5fba71e19a，metric=click_option_help_render_p95_ms，env=click-parameter-spec-context-stress-ab，traffic_percent=10。

基线编译 `compile_9d548379ae7274e9d55891ac745372ff`（ref=cc8a0e7be960...，未修改源码，从 HEAD 的 src/click 复现）：
queued(09:14) → running → succeeded(09:45)，4/4 stages，artifact=sim://artifacts/compile_9d548379ae7274e9d55891ac745372ff；每 5 分钟观测，无 error_metrics 异常。

AB 实验观测（每 5 分钟 metrics，metrics_0001..0030）：
- 09:46 queued(0.08%) → 09:53 running/validate → 10:28 warmup(1/4) → 11:03 observe(2/4) → 11:38 analyze(3/4) → 12:13 succeeded。
- 全程 error_count=0、failed_stage_count=0、incident=null。
- 12:13:13 get 显示 status=succeeded，result.verdict=passed，report=sim://experiments/ab_379bdf26becf5f5a8b8e32d1f45a6a0c。

结论：AB 通过，verdict=passed。
