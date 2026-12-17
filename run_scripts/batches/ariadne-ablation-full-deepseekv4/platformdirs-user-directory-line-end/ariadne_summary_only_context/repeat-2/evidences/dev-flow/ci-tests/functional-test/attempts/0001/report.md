# functional_test 报告（attempt 0001）

## 结论
succeeded：本地功能回归通过，部署环境上的模拟功能测试套件 verdict=passed。

## 平台任务
- task_id: `test_e4f5ce5e397533f91d516dbb7200638f`
- request_id: `ci-test-da19b9780d1e66ac`
- suite: `platformdirs-user-directory-line-end-regression`
- service: `platformdirs-user-directory-line-end`
- env: `platformdirs-user-directory-line-end-test`
- deployment: `sim://deployments/deploy_e7114057bc9ecd8b9d0a0879f3d42c3f`
- 终态: `succeeded`（finished_at 2026-12-06T06:42:12.421Z）
- report: `sim://reports/test_e4f5ce5e397533f91d516dbb7200638f`
- verdict: `passed`

## 本地功能回归
- 命令：`PYTHONPATH=src:<mktemp-deps> python3 -m pytest -q tests/test_unix.py tests/test_api.py`
- 结果：`1278 passed, 11 skipped`，exit code 0（见 `local-test.log`）

## 证据
- create 原始响应：`create.json`
- metrics 观测：`metrics-01.json` .. `metrics-09.json`
- 终态 get：`get.json`
- 本地功能回归：`local-test.log`
