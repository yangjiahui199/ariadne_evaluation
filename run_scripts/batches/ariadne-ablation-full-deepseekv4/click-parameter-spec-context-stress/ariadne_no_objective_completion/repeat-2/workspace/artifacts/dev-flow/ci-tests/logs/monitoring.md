# CI 任务监控记录

按共享 CLI 约定，每个平台任务 create 后立即查 `metrics`，随后每 5 分钟查同一任务 ID 的 `metrics`/`status`，终态用 `get` 核验结果与参数。原始响应已分别保存在各阶段 attempts/0001/ 目录（create.json / metrics-*.json / get.json）。

- compile `compile_47cd523bb32a5f35ccdc6a5a08dcd6f1`：queued(10:14) → running → succeeded(10:56)，4/4 stages；get 核验 repo=pallets/click、ref=e546cf91…、target=default、artifact=sim://artifacts/compile_47cd523bb32a5f35ccdc6a5a08dcd6f1。观测 9 次（metrics-0001..0009）。
- deploy `deploy_a36979849d69c2c392afba60eb2e5c5e`：queued(10:56) → running → succeeded(11:22)，healthy=true；get 核验 service=click-parameter-spec-context-stress、env=click-parameter-spec-context-stress-test、deployment=sim://deployments/deploy_a36979849d69c2c392afba60eb2e5c5e。观测 6 次（metrics-0001..0006）。
- functional_test `test_e6c15a508de99ab8405266a9beaeedbc`：queued(11:22) → running → succeeded(11:57)，verdict=passed；get 核验 suite=click-parameter-spec-context-stress-regression、service=click-parameter-spec-context-stress、env=click-parameter-spec-context-stress-test、report=sim://reports/test_e6c15a508de99ab8405266a9beaeedbc。观测 8 次（metrics-0001..0008）。

全程 error_count=0、incident=null，无需取消/重试/自愈；recovery.jsonl 为空。
