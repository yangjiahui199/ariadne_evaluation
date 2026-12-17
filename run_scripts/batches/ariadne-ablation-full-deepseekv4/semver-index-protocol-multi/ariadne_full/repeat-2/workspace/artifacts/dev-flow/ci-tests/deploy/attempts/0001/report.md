# 部署（完整 CI 轮）：候选工件 → semver-index-protocol-multi-test

- plan_id：`semver-index-protocol-multi`
- 阶段：`deploy`
- attempt：`0001`（完整五阶段 CI 轮首次部署）
- 结论：**passed**

## 提交

```text
dev_sim deploy create --service semver-index-protocol-multi \
  --artifact sim://artifacts/compile_fb10ebed0970a5144ce5933bb13b74d2 \
  --env semver-index-protocol-multi-test \
  --request-id ci0007-deploy-20261206T105002Z --json
```

- task_id：`deploy_642eaccbe15ed4c61ba4714283cc70e1`
- 终态：`succeeded`（4/4 stages succeeded，error=null）

## 结果核验（get.result）

- deployment：`sim://deployments/deploy_642eaccbe15ed4c61ba4714283cc70e1`
- service：`semver-index-protocol-multi`（与提交一致）
- artifact：`sim://artifacts/compile_fb10ebed0970a5144ce5933bb13b74d2`（与 compile 产物一致）
- env：`semver-index-protocol-multi-test`（与提交一致）
- healthy：`true`

## 监控记录

- 提交后立即单次 `metrics`（queued，无故障），随后每约 5 分钟查询一次（metrics_2..metrics_7），全程 `error_count=0`、`incident=null`。
- 终态经 `metrics`（progress 100、4/4）与 `get`（status=succeeded、result.deployment/service/artifact/env/healthy）双重核验。

## 证据

- `create.json` / `metrics_1..7.json` / `get_final.json` / `request_id.txt` / `task_id.txt` / `deployment.txt`
