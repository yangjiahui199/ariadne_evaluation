# deploy 阶段报告（attempts/0001）

- task_id: `deploy_b8db53c04bda985f627e0566695cbf2a`
- request_id: `ci-deploy-1795810942`
- service: `go-cmp-sort-compare-multi`
- artifact: `sim://artifacts/compile_ad8c778ae979529413234c8c8e3cf656`（与 compile 候选工件一致）
- env: `go-cmp-sort-compare-multi-test`

## 终态

- status: **succeeded**（finished_at 2026-11-27T20:44:38.419Z）
- 四阶段全部 succeeded：validate → provision → rollout → healthcheck
- deployment: `sim://deployments/deploy_b8db53c04bda985f627e0566695cbf2a`
- healthy: **true**
- 参数核验：get.result.service=`go-cmp-sort-compare-multi`、artifact=`sim://artifacts/compile_ad8c778ae979529413234c8c8e3cf656`、env=`go-cmp-sort-compare-multi-test` → 与提交一致。

## 监控（每 5 分钟一个检查点）

- 20:22:35Z queued → 20:27:44Z validate → 20:32:53Z provision → 20:38:03Z rollout → 20:43:13Z healthcheck → 20:44:38Z succeeded。
- 全程 error_count=0、incident=null，无失败、无自愈。
