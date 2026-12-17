# functional_test 报告（attempt 0001）

- 创建命令：`dev_sim test create --suite platformdirs-user-directory-line-end-regression --service platformdirs-user-directory-line-end --env platformdirs-user-directory-line-end-test --request-id ci-test-1796535799 --json`
- task_id：`test_fff3167e638beae7cb485d196ccb6a99`
- 终态：`succeeded`（progress 100）
- 报告引用：`sim://reports/test_fff3167e638beae7cb485d196ccb6a99`
- 参数回填：suite=platformdirs-user-directory-line-end-regression，service=platformdirs-user-directory-line-end，env=platformdirs-user-directory-line-end-test，verdict=passed。

## 本地功能回归（任务要求）

- 命令：`PYTHONPATH="src:/tmp/tmp.KocRqgkaS2" python3 -m pytest -q tests/test_unix.py tests/test_api.py`
- 退出码：0（1281 passed, 11 skipped），见 `pytest_local.out`。

## 监控证据

- `create.json`、`metrics-1.json`..`metrics-7.json`、`get-final.json`。
- 每 5 分钟轮询：queued → running(prepare→execute→assertions→report) → succeeded；error_metrics 全程 error_count=0、incident=null。

## 结论

functional_test 通过：suite/service/env 与部署一致，verdict=passed。
