# AB 实验报告（ab_validate / 0001）

- node_ref: dev_flow_ablation/ab_validate
- plan_id: semver-index-protocol
- 结论: succeeded（ab_action=tested）

## 实验参数

| 项 | 值 |
| --- | --- |
| baseline | sim://artifacts/compile_f710599b54dae3adc574abbd293f42a1（原始源码单独工件） |
| candidate | sim://artifacts/compile_bffcf95586a5b2f9d133b9a2278bb10d（当前 CI 候选工件） |
| metric | semver_existing_version_access_p95_ms |
| env | semver-index-protocol-multi-ab |
| traffic_percent | 10 |
| request_id | ab-semver-index-protocol-multi-0001-1796559622 |
| task_id | ab_2ab826dca56947fc1d8693573b97beb4 |

## 结果

- CLI get status: succeeded
- verdict: passed
- report: sim://experiments/ab_2ab826dca56947fc1d8693573b97beb4
- 四阶段：validate / warmup / observe / analyze 全部 succeeded

## 基线构建（独立记录）

- repo: python-semver/python-semver
- ref: e6f001866ef22b9fa181c467774e30b6437ce375bd932044e9c483fbea2949f5（原始源码 source 快照）
- 工件: sim://artifacts/compile_f710599b54dae3adc574abbd293f42a1
- request_id: compile-semver-index-protocol-ab-baseline-0001-1796557024
- task_id: compile_f710599b54dae3adc574abbd293f42a1

## 说明

任务仅要求取得实验成功终态（verdict=passed），未要求数值门槛；按 CLI 原始 verdict 核验，不推断未报告的收益或显著性。全程仅使用模拟平台，周期查询监控，任务提交/观测/工件证据已保存。
