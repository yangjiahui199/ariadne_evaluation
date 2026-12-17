# functional_test attempt 0001 报告

- 执行时间：2026-12-06T02:13:33Z 创建，2026-12-06T02:54:15Z 成功终态
- 结论：passed

## 平台任务

- task_id：`test_1ada1df100fdb10e3918fcb2863d0ec9`
- request_id：`ci-test-3bf5157-20261206T021333Z`
- suite：`packaging-arbitrary-version-list-regression`
- env：`packaging-arbitrary-version-list-test`（与本轮部署一致）
- service：`packaging-arbitrary-version-list`（与本轮部署一致）
- 终态：`succeeded`，`verdict=passed`（prepare/execute/assertions/report 四阶段均 succeeded）

## 报告

`sim://reports/test_1ada1df100fdb10e3918fcb2863d0ec9`

## 本地功能回归（任务要求，必须）

- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py tests/test_markers.py`
- 退出码：0（7929 passed, 1 skipped）
