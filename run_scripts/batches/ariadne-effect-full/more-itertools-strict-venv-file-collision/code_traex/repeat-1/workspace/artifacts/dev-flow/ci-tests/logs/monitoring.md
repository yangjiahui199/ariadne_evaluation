# CI 平台任务监控日志

统一规则：提交后立即单次 metrics；继续监听时每个 ID 每 5 分钟查一次，不按 remaining_seconds/progress 调整间隔。任务由 Agent 逐轮判断，不用脚本后台轮询。

## compile_43c8ac975e846ee7b748a58a777a2dc6 (ci-compile-strict-0001)

- 05:03:32Z metrics: queued 0.2% 0/4 → 继续
- 05:09:54Z metrics: running checkout 16.75% → 继续
- 05:15:01Z metrics: running dependencies 30.04% → 继续
- 05:20:06Z metrics: running dependencies 43.30% → 继续
- 05:25:11Z metrics: running compile 56.50% → 继续
- 05:30:17Z metrics: running compile 69.76% → 继续
- 05:35:22Z metrics: running package 82.98% → 继续
- 05:40:29Z metrics: running package 96.28% → 继续
- 05:41:55Z get: succeeded, artifact=sim://artifacts/compile_43c8ac975e846ee7b748a58a777a2dc6 → 通过

## deploy_c0b284ba2c900d10b4fbc7d6b5db296e (ci-deploy-strict-0001)

- 05:42:49Z metrics: queued 0.35% → 继续
- 05:48:05Z metrics: running validate 17.38% → 继续
- 05:53:09Z metrics: running provision 33.80% → 继续
- 05:58:13Z metrics: running provision 50.18% → 继续
- 06:03:16Z metrics: running rollout 66.55% → 继续
- 06:08:20Z metrics: running healthcheck 82.97% → 继续
- 06:13:36Z get: succeeded, healthy=true, deployment=sim://deployments/deploy_c0b284ba2c900d10b4fbc7d6b5db296e → 通过

## test_3a09c17fd7d41d6a2c69372cf2df931e (ci-test-strict-0001)

- 06:14:04Z metrics: queued 0.31% → 继续
- 06:19:18Z metrics: running prepare 16.52% → 继续
- 06:24:22Z metrics: running execute 32.19% → 继续
- 06:29:26Z metrics: running execute 47.86% → 继续
- 06:34:30Z metrics: running assertions 63.53% → 继续
- 06:39:33Z metrics: running report 79.19% → 继续
- 06:44:39Z metrics: running report 94.93% → 继续
- 06:46:17Z get: succeeded, verdict=passed, report=sim://reports/test_3a09c17fd7d41d6a2c69372cf2df931e → 通过

## 结论

compile → deploy → functional_test 三个平台任务均达到 succeeded 终态，且参数/工件/部署/套件绑定一致（artifact_alignment 通过）。无失败、无重试、无取消。
