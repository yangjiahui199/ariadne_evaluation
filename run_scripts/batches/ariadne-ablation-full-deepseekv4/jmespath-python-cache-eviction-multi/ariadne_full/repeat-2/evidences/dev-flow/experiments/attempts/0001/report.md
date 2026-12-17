# AB 实验报告（attempts/0001）

## 提交（AC-7.1~7.6）

- 命令：`dev_sim ab create --baseline sim://artifacts/compile_a81e90f46540777a35bc6867a003e7bd --candidate sim://artifacts/compile_0cebb0415505703a2842f6ec696553a0 --metric jmespath_existing_parse_hit_p95_ms --env jmespath-python-cache-eviction-multi-ab --traffic-percent 10 --request-id ab-validate-20261205T210239Z-0001 --project-root . --json`
- request-id：`ab-validate-20261205T210239Z-0001`
- task-id：`ab_144a2ee28efd03e75f35bddb989843de`

## 版本绑定

- baseline：`sim://artifacts/compile_a81e90f46540777a35bc6867a003e7bd`（原始源码独立工件，ref=baseline_snapshot `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`，compile task `compile_a81e90f46540777a35bc6867a003e7bd`）
- candidate：`sim://artifacts/compile_0cebb0415505703a2842f6ec696553a0`（本轮 CI 成功工件，source_snapshot `36d5ac8e6ac64ec0e1d46bbc4ebc24cf72c1c09cab54b4a697dcd10ed828f067`）
- 二者不同（variants_valid 通过）

## 参数

- metric：`jmespath_existing_parse_hit_p95_ms`
- env：`jmespath-python-cache-eviction-multi-ab`
- traffic_percent：10

## 终态（AC-7.7）

- `dev_sim ab get` status：`succeeded`
- result.verdict：`passed`
- result.report：`sim://experiments/ab_144a2ee28efd03e75f35bddb989843de`
- 4/4 stages 成功：validate / warmup / observe / analyze
- error：null；error_metrics.incident：null

## 原始证据

- 提交：`create.json`
- 终态：`get.json`
- 观测：`metrics-01.json` … `metrics-30.json`
- 日志：`logs.json`（15 条，next_after=15，has_more=false）

AB 实验 **成功**。
