# AB 对照实验报告（rotate_file_typical_p95_ms）

- 节点：dev_flow_ablation/ab_validate
- 实验任务 ID：`ab_7566de5883ba74c26c860cfac2696b43`
- request_id：`ab-boltons-rotation-retention-3cbb9de7-vs-c0cc1818`
- 状态：succeeded（终态）
- verdict：passed

## 参数

| 项 | 值 |
| --- | --- |
| baseline | `sim://artifacts/compile_73f9b4ef178e5873f0aad471fb0a08c5`（未修改源码，snapshot `3cbb9de7…`） |
| candidate | `sim://artifacts/compile_c0cc1818dceb38337ee7532a7a59fd77`（CI 通过工件，snapshot `05ddf9f1…`） |
| metric | `rotate_file_typical_p95_ms` |
| env | `boltons-rotation-retention-ab` |
| traffic_percent | 10 |

## 阶段

validate → warmup → observe → analyze 全部 succeeded。

## 结论

CLI `dev_sim ab get` 返回 `status=succeeded`、`result.verdict=passed`，实验通过。

原始结果：`artifacts/dev-flow/experiments/attempts/0001/get.response.json`
