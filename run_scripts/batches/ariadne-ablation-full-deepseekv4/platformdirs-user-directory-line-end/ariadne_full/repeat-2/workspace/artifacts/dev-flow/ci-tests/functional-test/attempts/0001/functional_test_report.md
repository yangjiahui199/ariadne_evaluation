# functional_test 报告（attempt 0001）

- 状态：passed
- source_snapshot：`1b7f7a57221e02253d1ff8704678c3b02366553ea461bd67be86b18c93199f3d`
- suite：`platformdirs-user-directory-line-end-regression`
- service：`platformdirs-user-directory-line-end`
- env：`platformdirs-user-directory-line-end-test`
- deployment：`sim://deployments/deploy_7cc5a2c7477cf413c364a5ffb7e0adf2`
- task_id：`test_5da467fbb0e222f6d8dc0efef80e6ac2`
- request_id：`ci-test-20261206T053355Z`

## 1. 本地功能回归（任务要求，local_test_required=true）

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py tests/test_api.py
```

- 退出码 0，`1279 passed, 11 skipped in 5.18s`。
- 原始输出见 `raw/local_test_output.txt`。

## 2. dev_sim test 终态

- `get` 返回 `status=succeeded`，prepare/execute/assertions/report 全部 succeeded。
- `result.report = sim://reports/test_5da467fbb0e222f6d8dc0efef80e6ac2`
- `result.suite = platformdirs-user-directory-line-end-regression`（与提交一致）
- `result.env = platformdirs-user-directory-line-end-test`（与部署环境一致）
- `result.service = platformdirs-user-directory-line-end`（与提交一致）
- `result.verdict = passed`
- 无 error，无 cancellation。

原始响应见 `raw/get_final.json`；监控观测见 `raw/metrics_0001.json`..`raw/metrics_0009.json`。
