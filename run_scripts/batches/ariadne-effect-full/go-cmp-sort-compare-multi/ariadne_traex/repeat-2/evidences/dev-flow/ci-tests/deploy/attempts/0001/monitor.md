# deploy 监控记录（attempts/0001）

- task_id: deploy_b8db53c04bda985f627e0566695cbf2a
- request_id: ci-deploy-1795810942
- service: go-cmp-sort-compare-multi
- artifact: sim://artifacts/compile_ad8c778ae979529413234c8c8e3cf656
- env: go-cmp-sort-compare-multi-test
- 提交时间: 2026-11-27T20:22:26.419Z
- 预计完成: 2026-11-27T20:44:38.419Z (duration_seconds=1332)

每 5 分钟一个检查点，逐轮查询 metrics。
- [20:22:35Z] metrics: queued, progress 0.67%, error_count=0, incident=null → 继续等待
- [20:27:44Z] metrics: running/validate, progress 23.89%, error_count=0, incident=null → 继续等待
- [20:32:53Z] metrics: running/provision, progress 47.09%, stages 1/4, error_count=0, incident=null → 继续等待
- [20:38:03Z] metrics: running/rollout, progress 70.33%, stages 2/4, error_count=0, incident=null → 继续等待
- [20:43:13Z] metrics: running/healthcheck, progress 93.64%, stages 3/4, error_count=0, incident=null → 即将完成，短等待后核验终态
