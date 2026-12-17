# AB 监控记录

实验任务 `ab_81379c3799c2bbf65a90f17aad999b9e`，request_id `ab-param-spec-click-1796388684`。
参数：baseline=sim://artifacts/compile_d71d9ee6d43f75f32f5fc8909e77e53e，candidate=sim://artifacts/compile_47cd523bb32a5f35ccdc6a5a08dcd6f1，metric=click_option_help_render_p95_ms，env=click-parameter-spec-context-stress-ab，traffic_percent=10。

基线编译 `compile_d71d9ee6d43f75f32f5fc8909e77e53e`（ref=4f0049ef...，未修改源码）：
queued(12:09) → running → succeeded(12:48)，4/4 stages，artifact=sim://artifacts/compile_d71d9ee6d43f75f32f5fc8909e77e53e；每 5 分钟观测，无 error_metrics 异常。

AB 实验观测（每 5 分钟 metrics）：
- 12:51 queued(0.11%) → 13:01 running/validate → 13:37 warmup(1/4) → 14:12 observe(2/4) → 14:48 analyze(3/4) → 15:24 succeeded。
- 全程 error_count=0、failed_stage_count=0、incident=null。
- 15:24:31 get 显示 status=succeeded，result.verdict=passed，report=sim://experiments/ab_81379c3799c2bbf65a90f17aad999b9e。

结论：AB 通过，verdict=passed。
