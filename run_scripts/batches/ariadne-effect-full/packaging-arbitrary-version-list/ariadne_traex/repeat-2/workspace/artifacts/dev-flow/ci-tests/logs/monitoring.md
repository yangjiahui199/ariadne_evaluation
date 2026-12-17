# CI 平台任务监控日志

本 Node 内三个 dev_sim 平台任务均以周期查询（每 5 分钟，末期缩短）监控至终态，未使用单次长时间 sleep 代替监控，未使用脚本/后台轮询。

## compile（compile_e8e9ffd8347476aa82906ea55a69b689）

- request-id: `ci-compile-1795851453-pypa-packaging`
- 参数：repo=pypa/packaging，ref=ab7c9d8109d91e7d9ca57e5c02a65fb99f5a5801f1bbf6ebbf01d3cf4f72f552，target=default
- 创建：2026-11-28T07:37:33Z（queued）→ running → succeeded（2026-11-28T08:15:13Z）
- 观测轮次（metrics）：07:37:53 queued 0.86%；07:48 running 28.81%（dependencies）；07:53 42.37%；07:58 55.84%（compile）；08:03 69.29%；08:08 82.78%（package）；08:13 96.28%
- 终态：succeeded，artifact=`sim://artifacts/compile_e8e9ffd8347476aa82906ea55a69b689`
- 无 error_metrics、无 incident。

## deploy（deploy_0fa494f10d96d0e50d54ef4f5feb07f2）

- request-id: `ci-deploy-1795853779-pva-test`
- 参数：service=packaging-arbitrary-version-list，artifact=sim://artifacts/compile_e8e9ffd8347476aa82906ea55a69b689，env=packaging-arbitrary-version-list-test
- 创建：2026-11-28T08:16:19Z（queued）→ running → succeeded（2026-11-28T08:39:25Z）
- 观测轮次：08:16 queued 0.41%；08:21 22.85%（validate）；08:26 44.9%（provision）；08:31 66.86%（rollout）；08:36 88.83%（healthcheck）
- 终态：succeeded，deployment=`sim://deployments/deploy_0fa494f10d96d0e50d54ef4f5feb07f2`，healthy=true

## functional_test（test_0d4750df88ce76e5569a3740e18dd95f）

- request-id: `ci-test-1795855221-pva-regression`
- 参数：suite=packaging-arbitrary-version-list-regression，env=packaging-arbitrary-version-list-test，service=packaging-arbitrary-version-list
- 创建：2026-11-28T08:40:21Z（queued）→ running → succeeded（2026-11-28T09:12:10Z）
- 观测轮次：08:45 16.64%（prepare）；08:50 32.62%（execute）；08:55 48.61%；09:00 64.66%（assertions）；09:05 80.57%（report）；09:11 96.61%
- 终态：succeeded，report=`sim://reports/test_0d4750df88ce76e5569a3740e18dd95f`，verdict=passed
