# Deploy — attempt 0001

## 结论

**passed**：dev_sim 部署任务 `deploy_c6a18c62083502d7b02967e54f8a1a1d` 终态 **succeeded**，四个阶段（validate/provision/rollout/healthcheck）全部 succeeded，返回 `deployment=sim://deployments/deploy_c6a18c62083502d7b02967e54f8a1a1d` 且 **healthy=true**。

## 平台部署（dev_sim）

```bash
dev_sim deploy create --service pygments-kotlin-companion-multi \
  --artifact sim://artifacts/compile_20496181f0234e9e59c6402a0e6bd00b \
  --env pygments-kotlin-companion-multi-test \
  --request-id ci-deploy-kotlin-companion-20261205T123619Z-0001 --json
```

| 字段 | 值 |
| --- | --- |
| task_id | `deploy_c6a18c62083502d7b02967e54f8a1a1d` |
| request_id | `ci-deploy-kotlin-companion-20261205T123619Z-0001` |
| service | `pygments-kotlin-companion-multi` |
| env | `pygments-kotlin-companion-multi-test` |
| artifact | `sim://artifacts/compile_20496181f0234e9e59c6402a0e6bd00b`（compile 阶段同一工件） |
| deployment | `sim://deployments/deploy_c6a18c62083502d7b02967e54f8a1a1d` |
| healthy | `true` |

阶段：validate=succeeded、provision=succeeded、rollout=succeeded、healthcheck=succeeded。

## 监控

每 5 分钟对同一 task_id 查询 `metrics`/`get`，无 `incident`；最终以 `get` 核验 `status=succeeded`、`healthy=true`、artifact/service/env 与提交一致后推进。原始观测见 `logs/metrics.jsonl`、`create.json`、`get.json`。
