# functional_test 报告（attempt 0001）

## 结论：succeeded，verdict=passed

- task_id：`test_7efe1d931c6e65767ffcfd3d7843820e`
- request_id：`ci-test-20261205T111212Z`
- suite：`humanize-distant-time-regression`
- env：`humanize-distant-time-test`
- service：`humanize-distant-time`
- 部署依赖：`sim://deployments/deploy_7de0aff718ac93f0d00a5a529e14387c`（同一部署，healthy=true）
- report：`sim://reports/test_7efe1d931c6e65767ffcfd3d7843820e`
- result.verdict：`passed`

四阶段全部 succeeded（prepare → execute → assertions → report），`error=null`。原始响应见 `create.json`、`get.json`。

本地功能回归（`python3 -m pytest -q tests/test_time.py tests/test_number.py`，638 passed）已在 unit_test 阶段执行并通过（AC-6），本地命令与平台功能测试证据独立。
