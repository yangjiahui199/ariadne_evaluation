已提交候选与基线两个 compile 任务并完成首轮 metrics 观测：

- 候选 compile：`compile_4616511dedcb158d88002259ffd16452`（request-id `t9-compile-candidate`，ref=`eb60e2b5…`，预计约 32 分钟）
- 基线 compile：`compile_f52790c20378819c7adcacaf8b0180d3`（request-id `t9-compile-baseline`，ref=`adfc0f76…`，预计约 47 分钟）

当前均在运行中，无错误。已启动 15 分钟定时唤醒，到点后继续查询同一任务 ID 的进度。