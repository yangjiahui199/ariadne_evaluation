# AB 实验报告（gofrs-uuid-urn-casefold）

- 实验 ID（task_id）：`ab_7bf69b67564e05cbe68d36c4df6b988a`
- request-id：`ab-urn-casefold-20261128-0130`
- 终态：`succeeded`
- verdict：`passed`
- 实验报告引用（CLI 返回）：`sim://experiments/ab_7bf69b67564e05cbe68d36c4df6b988a`

## 参数

| 项 | 值 |
| --- | --- |
| baseline | `sim://artifacts/compile_eeab0127497fab5069986491da465ee0`（未修改上游源码独立编译工件，ref `8e92dd59cc424aa59187d6a5a0f3b8b0de43ea3325bb08bf3038a5d6230d8b1d`） |
| candidate | `sim://artifacts/compile_2dbf025f91dabc69b41d0639e4d3db6b`（CI 通过工件，ref `92c6484e3d79abdbea6dc1a3e12f5356fae5bbe352eb738210e281dd09dfa021`） |
| metric | `canonical_uuid_parse_p95_ms` |
| env | `gofrs-uuid-urn-casefold-ab` |
| traffic_percent | `10` |

## 阶段

- validate：succeeded
- warmup：succeeded
- observe：succeeded
- analyze：succeeded

## 结论

CLI `ab get` 终态 `succeeded`，`result.verdict=passed`。实验参数与任务要求（指标、环境、流量 10%）一致；baseline 与 candidate 为不同工件且分别可追溯到未修改源码与 CI 候选源码。
