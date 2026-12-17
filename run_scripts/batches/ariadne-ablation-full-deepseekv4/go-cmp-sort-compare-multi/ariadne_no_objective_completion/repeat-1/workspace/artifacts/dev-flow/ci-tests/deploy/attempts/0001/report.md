# Deploy Report — attempt 0001（dev_sim 部署）

- status: passed
- service: go-cmp-sort-compare-multi
- artifact: sim://artifacts/compile_a3ba99acc39f368dd58075e853d3c992（来自 compile_a3ba99acc39f368dd58075e853d3c992）
- env: go-cmp-sort-compare-multi-test
- request-id: ci-test-deploy-20261205T113148Z
- task_id: deploy_c7002c33a3e127b5d1573c749060de65
- created_at: 2026-12-05T11:31:48.761Z
- finished_at: 2026-12-05T12:03:22.761Z（duration_seconds=1894）

## dev_sim deploy 提交与观测

- create（退出码 0，reused=false）：返回 id=deploy_c7002c33a3e127b5d1573c749060de65，status=queued，参数 service=go-cmp-sort-compare-multi、artifact=sim://artifacts/compile_a3ba99acc39f368dd58075e853d3c992、env=go-cmp-sort-compare-multi-test。
- 立即 metrics（metrics_0001）：status=queued，无错误、无 incident。
- 每 5 分钟 metrics（metrics_0002..0006）：queued → running，阶段 validate → provision → rollout → healthcheck 依次推进，error_count 恒为 0、incident 恒为 null。
- 终态 get：**status=succeeded**，progress_percent=100，四个阶段全部 succeeded。

## 结果核验

`get.result` 与提交参数一致：
- deployment = sim://deployments/deploy_c7002c33a3e127b5d1573c749060de65
- service = go-cmp-sort-compare-multi
- artifact = sim://artifacts/compile_a3ba99acc39f368dd58075e853d3c992
- env = go-cmp-sort-compare-multi-test
- **healthy = true**

## 结论

本轮有效 artifact 已部署到 go-cmp-sort-compare-multi-test，任务 succeeded 且 healthy=true。deploy: **passed**。
