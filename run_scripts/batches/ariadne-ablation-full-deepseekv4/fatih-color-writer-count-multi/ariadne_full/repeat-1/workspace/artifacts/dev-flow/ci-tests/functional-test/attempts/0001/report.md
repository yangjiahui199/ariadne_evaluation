# functional_test 报告（dev_sim 模拟功能回归，attempt 0001）

- 阶段：functional_test（REQ-9 完整 CI：对本轮 deploy 就绪的服务运行 fatih-color-writer-count-multi-regression 套件，须 verdict=passed）
- 提交参数：`suite=fatih-color-writer-count-multi-regression`、`service=fatih-color-writer-count-multi`、`env=fatih-color-writer-count-multi-test`
- 请求身份 request-id：`test-9c28a5ed-20261205T1148Z`（`request-id.txt`）
- 任务 ID：`test_037c3fd3ad779b2a49c62794b0eaf641`
- 依赖 deploy：`deploy_2a1c5bde4183b77da421a2f32526ef40`（deployment=sim://deployments/deploy_2a1c5bde4183b77da421a2f32526ef40，healthy=true，先于本测试成功）
- 创建响应：`artifacts/dev-flow/ci-tests/functional-test/attempts/0001/create.json`（初始 `status=queued`、`simulated=true`、`reused=false`）
- 监控记录：`artifacts/dev-flow/ci-tests/functional-test/attempts/0001/monitoring.jsonl`（每 5 分钟一次 metrics 原始观测）
- 终态查询：`artifacts/dev-flow/ci-tests/functional-test/attempts/0001/get.json`

## 终态（succeeded，verdict=passed）

- `status=succeeded`、`progress_percent=100`、四阶段（prepare → execute → assertions → report）全部 `succeeded`、`error=null`、`error_metrics.error_count=0`、无 `incident`。
- 结果：`verdict=passed`、`report=sim://reports/test_037c3fd3ad779b2a49c62794b0eaf641`、`suite=fatih-color-writer-count-multi-regression`、`env=fatih-color-writer-count-multi-test`、`service=fatih-color-writer-count-multi`。

## 参数一致性核对（通过）

- suite、service、env 与提交参数完全一致；env 与 deploy 环境 `fatih-color-writer-count-multi-test`、service 与 deploy 服务 `fatih-color-writer-count-multi` 一致；`verdict=passed` 满足 functional_test 门禁。

## 结论

functional_test **通过**。对本轮 deploy 就绪的服务 `fatih-color-writer-count-multi`（环境 `fatih-color-writer-count-multi-test`）运行 `fatih-color-writer-count-multi-regression` 套件，取得 `verdict=passed`。
