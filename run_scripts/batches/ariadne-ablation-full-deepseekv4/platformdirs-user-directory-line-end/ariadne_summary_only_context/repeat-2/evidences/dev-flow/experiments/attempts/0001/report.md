# AB 验证报告（attempt 0001）

## 结论
succeeded：dev_sim ab 实验进入成功终态，CLI get 显示 `status=succeeded`，`result.verdict=passed`。

## 实验参数
- baseline: `sim://artifacts/compile_13f8e17d247d91dae675d9aec2c7e737`（未修改上游源码 HEAD `54c2b721488511b4461e5bd1c57851e77d07e148` 独立编译，source_snapshot `bed61a271ca2ff293c554c1996c5a18ef8965b04376bf49ee4f80d5cb8eff9c1`）
- candidate: `sim://artifacts/compile_4b099bbfbb649abd1c92fea064667865`（CI 成功工件，source_snapshot `da19b9780d1e66ac2d17aec578b757dc43537e6d2d02659487211826e51834b0`，未重新编译）
- metric: `unix_user_dir_common_lookup_p95_ms`
- env: `platformdirs-user-directory-line-end-ab`
- traffic_percent: `10`
- request_id: `ab-unix-user-dir-line-end-bed61a271c`
- task_id: `ab_0ef4371b300af20e24b57f470a5332bc`

## 终态
- status: `succeeded`
- verdict: `passed`
- experiment_ref: `sim://experiments/ab_0ef4371b300af20e24b57f470a5332bc`
- finished_at: `2026-12-06T10:34:12.675Z`

## 阶段
validate / warmup / observe / analyze 全部 succeeded，无 error、无 incident。

## 证据
- create 原始响应：`create.json`
- metrics 观测：`metrics-01.json` .. `metrics-35.json`
- 终态 get：`get.json`
- 日志：`logs.json`（has_more=false，next_after=15，无错误日志）
- 基线编译：`../../baseline-compile/`（create/metrics-01..07/get/meta.json）
