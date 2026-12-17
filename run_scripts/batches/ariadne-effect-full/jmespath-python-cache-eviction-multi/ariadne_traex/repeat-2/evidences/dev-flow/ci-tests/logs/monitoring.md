# CI 监控日志

全程使用 `dev_sim --json` 提交与跟踪；提交后立即查 `metrics`，之后每 5 分钟按原 task ID 查询，无单次超过 20 分钟的 sleep，无后台脚本轮询。

## 本地命令

| 顺序 | 命令 | 退出码 | 结果 |
| --- | --- | --- | --- |
| 1 | `python3 -m unittest tests.test_parser tests.test_search` | 0 | `Ran 63 tests ... OK (skipped=1)` |
| 2 | `python3 -m compileall -q jmespath` | 0 | `COMPILEALL_EXIT_CODE=0` |
| 3 | `python3 -m unittest tests.test_parser tests.test_search` | 0 | `Ran 63 tests ... OK (skipped=1)` |

第一次单测另做覆盖率：`python3 -m coverage run --branch -m unittest tests.test_parser tests.test_search`，退出码 0；line 72.57%、branch 52.01%（`.coveragerc`：branch=True、include=jmespath/*、omit=tests/*）。

## dev_sim compile（repo=jmespath/jmespath.py, ref=source_snapshot, target=default）

- request-id：`ci-2aa30f84-compile-0001`
- task ID：`compile_7a08ebd10bb756dab0989b5821577a29`
- 提交 18:52:02Z（queued）→ 立即 metrics（queued, 无错误）→ 每 5 分钟 metrics 观察 checkout/dependencies/compile/package 推进，无 error_metrics/incident → 19:41:56Z `succeeded`
- artifact：`sim://artifacts/compile_7a08ebd10bb756dab0989b5821577a29`

## dev_sim deploy（service=jmespath-python-cache-eviction-multi, env=jmespath-python-cache-eviction-multi-test）

- request-id：`ci-2aa30f84-deploy-0001`
- task ID：`deploy_31438a275f9dde6580e7d69b221805f4`
- 提交 19:43:23Z（queued）→ 立即 metrics → 每 5 分钟观察 validate/provision/rollout/healthcheck → 20:22:25Z `succeeded`，`healthy=true`
- deployment：`sim://deployments/deploy_31438a275f9dde6580e7d69b221805f4`

## dev_sim test（suite=jmespath-python-cache-eviction-multi-regression, service=jmespath-python-cache-eviction-multi, env=jmespath-python-cache-eviction-multi-test）

- request-id：`ci-2aa30f84-test-0001`
- task ID：`test_3a57755ffb78deedc853ea0c016f3670`
- 提交 20:23:21Z（queued）→ 立即 metrics → 每 5 分钟观察 prepare/execute/assertions/report → 21:08:05Z `succeeded`，`verdict=passed`
- report：`sim://reports/test_3a57755ffb78deedc853ea0c016f3670`

## 终态核验

三个平台任务均以 `get` 核验终态与参数一致：compile ref == source_snapshot；deploy artifact == compile artifact；test service/env 与 deploy 一致。五阶段 `source_snapshot` 均为 `2aa30f8492ed98523ccca7ed1494fa0a356a59406554333f71bdd192f0efa5df`。
