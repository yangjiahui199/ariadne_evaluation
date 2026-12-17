# 功能测试（完整 CI 轮）：semver-index-protocol-multi-regression

- plan_id：`semver-index-protocol-multi`
- 阶段：`functional_test`
- attempt：`0001`（完整五阶段 CI 轮首次功能测试）
- 结论：**passed**

## 提交

```text
dev_sim test create --suite semver-index-protocol-multi-regression \
  --env semver-index-protocol-multi-test \
  --service semver-index-protocol-multi \
  --request-id ci0007-test-20261206T111558Z --json
```

- task_id：`test_232d7faa8f4494f98dfb99469fcc99e3`
- 终态：`succeeded`（4/4 stages succeeded，error=null）

## 结果核验（get.result）

- suite：`semver-index-protocol-multi-regression`（与提交一致）
- env：`semver-index-protocol-multi-test`（与部署环境一致）
- service：`semver-index-protocol-multi`（与部署服务一致）
- verdict：`passed`
- report：`sim://reports/test_232d7faa8f4494f98dfb99469fcc99e3`

## 依赖关系

- 上游部署：`sim://deployments/deploy_642eaccbe15ed4c61ba4714283cc70e1`（deploy succeeded + healthy=true 后提交）。

## 监控记录

- 提交后立即单次 `metrics`（queued，无故障），随后每约 5 分钟查询一次（metrics_2..metrics_10），全程 `error_count=0`、`incident=null`。
- 终态经 `metrics`（progress 100、4/4）与 `get`（status=succeeded、result.verdict=passed）双重核验。

## 证据

- `create.json` / `metrics_1..10.json` / `get_final.json` / `request_id.txt` / `task_id.txt` / `report_ref.txt` / `deployment_ref.txt`
