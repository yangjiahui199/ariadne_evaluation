# CI 监控与自愈日志

本 CI 执行一次通过，未发生失败或自愈（recovery_refs=[]）。

## 任务与身份
- compile: request_id=mirl-ci-compile-16c11b1b, task_id=compile_25fa570df2f3fce9ebf4e7083011cc7f
  - repo=more-itertools/more-itertools ref=16c11b1b480d0671ee6be460eaf1f52db46b239e5f269241e492872dc479b359 target=default
  - 14:02:16Z 提交 → 14:48:00Z succeeded (duration 2744s)
- deploy: request_id=mirl-ci-deploy-25fa570d, task_id=deploy_1ccbc6c39447a9394043575f89c94119
  - service=more-itertools-large-range artifact=sim://artifacts/compile_25fa570df2f3fce9ebf4e7083011cc7f env=more-itertools-large-range-test
  - 14:48:41Z 提交 → 15:21:00Z succeeded healthy=true
- test: request_id=mirl-ci-test-1ccbc6c3, task_id=test_6b5df9f474b64511235aa9e99b526bee
  - suite=more-itertools-large-range-regression env=more-itertools-large-range-test service=more-itertools-large-range
  - 15:21:23Z 提交 → 15:54:37Z succeeded verdict=passed

## 监控（每 ~5 分钟查询一次 metrics）
- compile: 14:03 queued(1.62%) → 14:10 running/checkout(17.65%) → 14:15 dependencies(28.86%) → 14:20 dependencies(40.01%) → 14:25 dependencies(51.08%) → 14:30 compile(62.24%) → 14:35 compile(73.4%) → 14:40 package(84.55%) → 14:46 package(95.65%) → 14:48 get=succeeded(100%)
- deploy: 14:48 queued(0.3%) → 14:54 validate(17.49%) → 14:59 provision(33.21%) → 15:04 provision(48.95%) → 15:09 rollout(64.69%) → 15:14 healthcheck(80.41%) → 15:21 get=succeeded healthy=true
- test: 15:21 queued(0.37%) → 15:26 prepare(16.2%) → 15:31 execute(31.45%) → 15:36 execute(46.84%) → 15:42 assertions(62.13%) → 15:47 report(77.39%) → 15:53 report(95.72%) → 15:54 get=succeeded verdict=passed

全程 error_count=0、incident=null，无失败、无取消、无重试。
