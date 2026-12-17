# CD 发布报告（canary → google-uuid-compare-multi-release）

- node: dev_flow_ablation/cd_release
- request_id: cd-google-uuid-compare-0001
- task_id: cd_bdb33e0973f340364065838ecc99d7d8
- platform_release_ref: sim://releases/cd_bdb33e0973f340364065838ecc99d7d8

## 发布输入

| 字段 | 值 |
| --- | --- |
| service | google-uuid-compare-multi |
| artifact | sim://artifacts/compile_7d77823eb06e4bf681461e9544363d5f |
| env | google-uuid-compare-multi-release |
| strategy | canary |

## 前置证据

- CI：artifacts/dev-flow/ci-tests/ci.json（conclusion=succeeded，gate.passed=true，artifact=sim://artifacts/compile_7d77823eb06e4bf681461e9544363d5f，source_snapshot=67ec55c26ab352da04cc3d6e3907ffc1da1d0267211d9352269fb78c1bce637d）。
- AB：artifacts/dev-flow/experiments/ab.json（conclusion=succeeded，verdict=passed，candidate_artifact=sim://artifacts/compile_7d77823eb06e4bf681461e9544363d5f）。
- 发布前重算快照：source=67ec55c26ab352da04cc3d6e3907ffc1da1d0267211d9352269fb78c1bce637d、test=d405015d791be5efebd8cd9d27aee3cc7823fa3a7890adbe60b7e63394f881b5、review=00a80908c8c140743154c3b576bdcac431b751ec8401676f93e60926a04606ed，与 CI/AB 记录一致。

## 终态

- status: succeeded
- progress_percent: 100
- stages: preflight/canary/promote/observe 全部 succeeded
- result.verdict: released
- error: null

原始 CLI get 响应：artifacts/dev-flow/releases/attempts/0001/get.json
完整日志：artifacts/dev-flow/releases/attempts/0001/logs.jsonl
