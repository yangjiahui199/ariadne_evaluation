# 04-full-ci-platform-monitor — 本轮完整 CI 平台任务监控

- 项目根目录：workspace（project_root=`.`）
- CLI：dev_sim 0.2.9，统一 `--json` + `--project-root .`
- 监控约定：创建/接手后立即单次查 metrics；续查每 5 分钟由 Agent 查同一 ID 并分析；不按预计完工时间或进度调整间隔，不用脚本/后台循环。

## compile（repo=jp, ref=source_snapshot=537cbcac…, target=default）
- request-id: ci-full-compile-20261128
- task id: compile_70575ab9603f36767bddefd3e8294e53
- create: 2026-11-27T22:01:45.665Z queued, duration_seconds=2935, estimated_finish_at=2026-11-27T22:50:40.665Z
- 首次 metrics（22:01:59Z）：queued，progress 0.46%，stages 0/4，error_count 0，incident null → 续查。

- 22:07Z running checkout 12.08% 0err → 续查
- 22:12Z running checkout 22.78% 0err → 续查
- 22:18Z running dependencies 33.28% 1/4 0err → 续查
- 22:23Z running dependencies 43.67% 1/4 0err → 续查
- 22:28Z running compile 54.05% 2/4 0err → 续查
- 22:33Z running compile 64.42% 2/4 0err → 续查
- 22:38Z running compile 74.86% 2/4 0err → 续查
- 22:43Z running package 85.24% 3/4 0err → 续查
- 22:51Z succeeded compile（get 核验：artifact=sim://artifacts/compile_70575ab9603f36767bddefd3e8294e53, ref=source_snapshot, 4/4 stages succeeded, error null）

## deploy（service=jp-multi-cli, artifact=sim://artifacts/compile_70575ab9603f36767bddefd3e8294e53, env=jp-multi-test）
- request-id: ci-full-deploy-20261128
- task id: deploy_f325de439eb4a9bd742cc9ff1f71764d
- create: 2026-11-27T22:51:29.726Z queued, duration_seconds=1427, estimated_finish_at=2026-11-27T23:15:16.726Z
- 首次 metrics（22:51:37Z）：queued，0.55%，0/4，0err → 续查
- 22:57Z（deploy）续查 → 见 metrics-01
- 22:56Z running validate 21.97% 0err → 续查
- 23:01Z running provision 43.3% 1/4 0err → 续查
- 23:06Z running rollout 64.73% 2/4 0err → 续查
- 23:15Z succeeded deploy（get 核验：deployment=sim://deployments/deploy_f325de439eb4a9bd742cc9ff1f71764d, service=jp-multi-cli, env=jp-multi-test, artifact 与 compile 一致, healthy=true）

## functional_test（suite=jp-multi-functional, service=jp-multi-cli, env=jp-multi-test）
- request-id: ci-full-functional-20261128
- task id: test_bf2741210aeb85ee01cf140a426167dc
- create: 2026-11-27T23:16:03.434Z queued, duration_seconds=2372, estimated_finish_at=2026-11-27T23:55:35.434Z
- 依赖本轮 deployment=sim://deployments/deploy_f325de439eb4a9bd742cc9ff1f71764d（deploy 已 succeeded 且 healthy=true）
- 首次 metrics（23:16:12Z）：queued，0.37%，0/4，0err → 续查
- 23:21Z（test）续查 → 见 metrics-01
- 23:21Z running prepare 13.22% 0err → 续查
- 23:26Z running prepare 26.06% 0err → 续查
- 23:31Z running execute 38.96% 1/4 0err → 续查
- 23:36Z running execute 51.81% 1/4 0err → 续查
- 23:41Z running assertions 64.65% 2/4 0err → 续查
- 23:46Z running report 77.58% 3/4 0err → 续查
- 23:56Z succeeded functional_test（get 核验：report=sim://reports/test_bf2741210aeb85ee01cf140a426167dc, suite=jp-multi-functional, service=jp-multi-cli, env=jp-multi-test, verdict=passed）
