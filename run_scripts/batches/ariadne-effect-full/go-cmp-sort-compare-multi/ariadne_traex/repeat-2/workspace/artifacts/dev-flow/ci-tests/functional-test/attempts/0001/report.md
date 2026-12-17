# functional_test 阶段报告（attempts/0001）

- task_id: `test_1d88ba42412385b0913f6045c81d80a0`
- request_id: `ci-test-1795812311`
- suite: `go-cmp-sort-compare-multi-regression`
- env: `go-cmp-sort-compare-multi-test`
- service: `go-cmp-sort-compare-multi`
- 依赖部署: `sim://deployments/deploy_b8db53c04bda985f627e0566695cbf2a`（本轮 deploy 成功后就绪）

## 终态

- status: **succeeded**（finished_at 2026-11-27T21:30:08.011Z）
- 四阶段全部 succeeded：prepare → execute → assertions → report
- report: `sim://reports/test_1d88ba42412385b0913f6045c81d80a0`
- verdict: **passed**
- 参数核验：get.result.suite=`go-cmp-sort-compare-multi-regression`、env=`go-cmp-sort-compare-multi-test`、service=`go-cmp-sort-compare-multi` → 与提交一致。

## 监控（每 5 分钟一个检查点）

- 20:45:25Z queued → 20:50:32Z prepare → 21:00:51Z execute → 21:11:10Z assertions → 21:21:27Z report → 21:30:08Z succeeded。
- 全程 error_count=0、incident=null，无失败、无自愈。
