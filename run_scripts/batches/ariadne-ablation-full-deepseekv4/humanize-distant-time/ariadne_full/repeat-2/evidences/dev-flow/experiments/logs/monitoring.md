# AB 监控日志

基线编译任务 `compile_e922358fd0317e985aa260e3eea9b9ab`（request-id `ab-baseline-compile-20261205T120619Z`，repo=python-humanize/humanize，ref=c6c168ab…，target=default）：

- 12:06:19Z 提交，queued，est 12:42:41Z
- 12:12 queued→running，checkout，16.19%，0 错误
- 12:17 dependencies，30.17%，1/4，0 错误
- 12:22 dependencies，44.12%，0 错误
- 12:27 compile，58.12%，2/4，0 错误
- 12:32 compile，72.08%，0 错误
- 12:37 package，86.78%，3/4，0 错误
- 12:42 succeeded，100%，4/4，artifact=sim://artifacts/compile_e922358fd0317e985aa260e3eea9b9ab

AB 实验 `ab_c39dbdd51426c9f2e7c2b66b46adb6df`（request-id `ab-validate-20261205T124322Z`，metric=naturaltime_short_delta_p95_ms，env=humanize-distant-time-ab，traffic 10%）：

- 12:43:22Z 提交，queued，est 15:22:35Z
- 12:48 queued，3.42%，0 错误
- 12:54 running，validate，6.68%，0 错误
- 13:24 validate，25.89%，0 错误
- 13:29 warmup，29.07%，1/4，0 错误
- 14:06 observe，54.58%，2/4，0 错误
- 14:45 analyze，76.94%，3/4，0 错误
- 15:21 analyze，99.29%，0 错误
- 15:23 succeeded，100%，4/4，verdict=passed，incident=null，error_count=0

全程无 requires_stop、无 error_metrics 异常，无需自愈；未新建重复任务，始终查询同一 ID。
