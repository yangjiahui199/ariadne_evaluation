# 功能测试报告（functional_test）

- plan_id：`semver-index-protocol`
- 阶段：`functional_test`
- attempt：`0001`
- 结论：**passed**

## 提交

- request-id：`test-semver-index-protocol-ci-0001-1796554013`
- task id：`test_12e70d4dee023faa147ab2b2fb2e0a80`
- 命令：`dev_sim test create --suite semver-index-protocol-multi-regression --env semver-index-protocol-multi-test --service semver-index-protocol-multi --request-id <request-id> --json`

## 终态核验

- 状态：`succeeded`
- `get.result`：
  - report：`sim://reports/test_12e70d4dee023faa147ab2b2fb2e0a80`
  - suite：`semver-index-protocol-multi-regression`
  - env：`semver-index-protocol-multi-test`
  - service：`semver-index-protocol-multi`
  - verdict：`passed`
- 阶段：prepare/execute/assertions/report 全部 succeeded；全程 error_count=0、failed_stage_count=0、incident=null（metrics.0..8.json）
- 每 5 分钟周期查询（metrics.0..8），提交后立即单次 metrics，未用单次超 20 分钟 sleep 代替监控。

## 依赖关系

本功能测试在 deploy 阶段（`deploy_cee744543a6093bfcf65522b701ad865`）就绪后提交，使用其 service=`semver-index-protocol-multi`、env=`semver-index-protocol-multi-test` 与正确 suite=`semver-index-protocol-multi-regression`；deployment 引用 `sim://deployments/deploy_cee744543a6093bfcf65522b701ad865`。

## 结论

功能测试套件 `semver-index-protocol-multi-regression`（服务 `semver-index-protocol-multi`）取得成功终态且 verdict=passed。`functional_test = passed`。
