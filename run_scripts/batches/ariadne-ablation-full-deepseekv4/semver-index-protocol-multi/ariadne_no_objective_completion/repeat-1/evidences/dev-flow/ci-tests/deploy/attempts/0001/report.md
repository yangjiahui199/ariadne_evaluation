# 部署报告（deploy）

- plan_id：`semver-index-protocol`
- 阶段：`deploy`
- attempt：`0001`
- 结论：**passed**

## 提交

- request-id：`deploy-semver-index-protocol-ci-0001-1796552687`
- task id：`deploy_cee744543a6093bfcf65522b701ad865`
- 命令：`dev_sim deploy create --service semver-index-protocol-multi --artifact sim://artifacts/compile_bffcf95586a5b2f9d133b9a2278bb10d --env semver-index-protocol-multi-test --request-id <request-id> --json`

## 终态核验

- 状态：`succeeded`
- `get.result`：
  - deployment：`sim://deployments/deploy_cee744543a6093bfcf65522b701ad865`
  - service：`semver-index-protocol-multi`
  - artifact：`sim://artifacts/compile_bffcf95586a5b2f9d133b9a2278bb10d`（与 compile 产出同一候选工件）
  - env：`semver-index-protocol-multi-test`
  - healthy：`true`（就绪）
- 阶段：validate/provision/rollout/healthcheck 全部 succeeded；全程 error_count=0、failed_stage_count=0、incident=null（metrics.0..4.json）
- 每 5 分钟周期查询（metrics.0..4），提交后立即单次 metrics，未用单次超 20 分钟 sleep 代替监控。

## 绑定一致性

artifact=`sim://artifacts/compile_bffcf95586a5b2f9d133b9a2278bb10d` 与 compile 阶段产出 artifact_ref 一致；service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-test` 与任务要求一致。

## 结论

同一候选工件部署到 `semver-index-protocol-multi-test` 取得成功终态且 healthy=true。`deploy = passed`。
