# functional_test 报告（attempt 0001，T9）

- 节点：`dev_flow_ablation/ci_test`
- 阶段：`functional_test`
- 生成时间（UTC）：2026-12-05T17:25:00Z
- 结论：`passed`

## 提交参数

- request-id：`t9-ci-functest-5312e060-20261205T164626Z`
- task id：`test_3573223d253b4a5c2241350da3de093b`
- `--suite jmespath-python-cache-eviction-multi-regression --env jmespath-python-cache-eviction-multi-test --service jmespath-python-cache-eviction-multi`

## 结果

- 监控：提交后立即 `metrics`，此后每 5 分钟周期查询（共 9 次 metrics 观测），最终 `status=succeeded`、`progress_percent=100`、`stages_succeeded=4/4`。
- 阶段：prepare ✓ → execute ✓ → assertions ✓ → report ✓
- `get.result.verdict`：`passed`
- 报告引用：`sim://reports/test_3573223d253b4a5c2241350da3de093b`

## 依赖

- 针对本轮部署 `sim://deployments/deploy_4b1bde2184fafcedd9fefc84dd013188`（deploy 任务 `deploy_4b1bde2184fafcedd9fefc84dd013188`）运行，候选工件 `sim://artifacts/compile_24941dd54f95046fe529a001c1f7eb01`。
- 第二次 UT（attempt 0008）退出码 0，作为本地功能回归证据。

结论：`passed`。
