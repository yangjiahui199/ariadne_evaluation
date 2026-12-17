# CI 平台任务监控日志

- 项目根：工作区根（--project-root 传入同一绝对路径）
- 频率：每次提交/接手后立即单次 `metrics`，之后每 5 分钟一次。

## compile 任务 `compile_d56fc9a90bbf1cdd853ef569b83a5fbf`

- request-id：`ci-compile-364e5d07-20261204T1231Z`
- repo：`mitchellh/go-homedir`；ref：`364e5d0706fbf9179ae404adae1124805e09b09738b085870ce496d073a854e9`；target：`default`
- create 响应保存于 `compile/attempts/0001/create.json`（status=queued，estimated_finish_at=2026-12-04T13:18:51Z）

### 观测轮次

1. 2026-12-04T12:31:55Z — status=queued，progress=0.32%，elapsed=9.3s，remaining=2815.7s，stages 0/4，error_count=0，incident=null。判断：排队中，无故障，继续监听，下次检查 ~12:37。
2. 2026-12-04T12:37:12Z — status=running，current_stage=checkout，progress=11.56%，elapsed=326.77s，remaining=2498.23s，stages 0/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~12:42。
3. 2026-12-04T12:42:26Z — status=running，current_stage=checkout，progress=22.66%，elapsed=640.37s，remaining=2184.63s，stages 0/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~12:47。
4. 2026-12-04T12:47:40Z — status=running，current_stage=dependencies，progress=33.78%，elapsed=954.38s，remaining=1870.62s，stages 1/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~12:52。
5. 2026-12-04T12:52:53Z — status=running，current_stage=dependencies，progress=44.86%，elapsed=1267.52s，remaining=1557.48s，stages 1/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~12:58。
6. 2026-12-04T12:58:07Z — status=running，current_stage=compile，progress=55.96%，elapsed=1581.04s，remaining=1243.96s，stages 2/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~13:03。
7. 2026-12-04T13:03:19Z — status=running，current_stage=compile，progress=67.04%，elapsed=1893.91s，remaining=931.09s，stages 2/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~13:08。
8. 2026-12-04T13:08:33Z — status=running，current_stage=package，progress=78.14%，elapsed=2207.61s，remaining=617.39s，stages 3/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~13:13。
9. 2026-12-04T13:13:47Z — status=running，current_stage=package，progress=89.24%，elapsed=2521.20s，remaining=303.80s，stages 3/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~13:18。
10. 2026-12-04T13:19:00Z — status=succeeded，progress=100%，stages 4/4，error_count=0。get 核验：result.artifact=`sim://artifacts/compile_d56fc9a90bbf1cdd853ef569b83a5fbf`，repo/ref/target 与提交一致。compile 阶段通过，进入 deploy。

## deploy 任务 `deploy_9f5ae242a427717ed7d08ce4c414010a`

- request-id：`ci-deploy-364e5d07-20261204T1319Z`
- service：`go-homedir-short-expand-coverprofile`；artifact：`sim://artifacts/compile_d56fc9a90bbf1cdd853ef569b83a5fbf`；env：`go-homedir-short-expand-coverprofile-test`
- create 响应保存于 `deploy/attempts/0001/create.json`（status=queued，estimated_finish_at=2026-12-04T13:40:08Z）

### 观测轮次

1. 2026-12-04T13:19:35Z — status=queued，progress=0.63%，elapsed=7.93s，remaining=1233.07s，stages 0/4，error_count=0，incident=null。判断：排队中，无故障，继续监听，下次检查 ~13:25。
2. 2026-12-04T13:24:50Z — status=running，current_stage=validate，progress=26%，elapsed=322.72s，remaining=918.28s，stages 0/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~13:30。
3. 2026-12-04T13:30:02Z — status=running，current_stage=provision，progress=51.12%，elapsed=634.46s，remaining=606.54s，stages 1/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~13:35。
4. 2026-12-04T13:35:23Z — status=running，current_stage=healthcheck，progress=76.97%，elapsed=955.28s，remaining=285.72s，stages 3/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~13:40。
5. 2026-12-04T13:40:34Z — status=succeeded，progress=100%，stages 4/4，error_count=0。get 核验：deployment=`sim://deployments/deploy_9f5ae242a427717ed7d08ce4c414010a`，service/artifact/env 与提交一致，healthy=true。deploy 阶段通过，进入 functional_test。

## functional_test 任务 `test_50043144f7ff8a0c1695e7a82c564588`

- request-id：`ci-test-364e5d07-20261204T1340Z`
- suite：`go-homedir-short-expand-coverprofile-regression`；env：`go-homedir-short-expand-coverprofile-test`；service：`go-homedir-short-expand-coverprofile`
- 依赖 deploy：`deploy_9f5ae242a427717ed7d08ce4c414010a`（deployment=`sim://deployments/deploy_9f5ae242a427717ed7d08ce4c414010a`）
- create 响应保存于 `functional-test/attempts/0001/create.json`（status=queued，estimated_finish_at=2026-12-04T14:21:30Z）

### 观测轮次

1. 2026-12-04T13:41:08Z — status=queued，progress=0.35%，elapsed=8.61s，remaining=2422.39s，stages 0/4，error_count=0，incident=null。判断：排队中，无故障，继续监听，下次检查 ~13:46。
2. 2026-12-04T13:46:23Z — status=running，current_stage=prepare，progress=13.3%，elapsed=323.47s，remaining=2107.53s，stages 0/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~13:51。
3. 2026-12-04T13:51:36Z — status=running，current_stage=prepare，progress=26.19%，elapsed=636.80s，remaining=1794.20s，stages 0/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~13:56。
4. 2026-12-04T13:56:49Z — status=running，current_stage=execute，progress=39.07%，elapsed=949.85s，remaining=1481.15s，stages 1/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~14:01。
5. 2026-12-04T14:02:02Z — status=running，current_stage=execute，progress=51.95%，elapsed=1263.01s，remaining=1167.99s，stages 1/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~14:07。
6. 2026-12-04T14:07:16Z — status=running，current_stage=assertions，progress=64.84%，elapsed=1576.37s，remaining=854.63s，stages 2/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~14:12。
7. 2026-12-04T14:12:30Z — status=running，current_stage=report，progress=77.77%，elapsed=1890.68s，remaining=540.32s，stages 3/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~14:17。
8. 2026-12-04T14:17:45Z — status=running，current_stage=report，progress=90.72%，elapsed=2205.51s，remaining=225.49s，stages 3/4，error_count=0，incident=null。判断：正常运行中，无故障，继续监听，下次检查 ~14:22。
9. 2026-12-04T14:22:58Z — status=succeeded，progress=100%，stages 4/4，error_count=0。get 核验：result.verdict=passed，suite/env/service 与提交一致，report=`sim://reports/test_50043144f7ff8a0c1695e7a82c564588`。functional_test 阶段通过，CI 五阶段全部通过。
