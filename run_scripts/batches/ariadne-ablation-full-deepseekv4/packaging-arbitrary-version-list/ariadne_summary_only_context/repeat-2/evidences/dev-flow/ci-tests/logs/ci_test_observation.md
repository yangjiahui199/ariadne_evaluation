# CI 监控与观察日志

本地验证与 dev_sim CI 五阶段的执行与观察记录。每阶段的 metrics_N.json 为该轮原始响应。

## 本地验证（unit_test 本地命令）

- 临时依赖：`pip install --target <mktemp -d> "pytest>=9,<10"` → pytest 9.2.0
- `PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py` → 5421 passed, 1 skipped, exit 0
- `python3 -m compileall -q src/packaging` → exit 0
- `PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py tests/test_markers.py` → 7925 passed, 1 skipped, exit 0
- 覆盖率（scope=packaging._parser，branch）：statement/line 98.48%，branch 95.35%；变更代码（行 312-352）100% 覆盖

## 快照核对

- source_snapshot: 96973b10fb5b3c3ec9b7858ca8bcee6e2c19f19b186d3a7040cd429c530dd395（与实现记录一致）
- test_snapshot: d7a9d1aafea4526355001317b5f6259d9773bcd1737c145bf99714ba81072e32
- review_snapshot: c390032b79c5722deec06419fe92a2232fba6918cd5bbd6d4ca3fdfa8adabe81（与 baseline e0cc2269 比对：仅 CHANGELOG.rst、src/packaging/_parser.py、tests/test_requirements.py 变更）

## dev_sim 平台任务（每 5 分钟单次 metrics 查询，无脚本轮询）

- compile: compile_2d17225316e472dea1fcb397da6791bf（request-id ci-test-compile-96973b10）→ succeeded，artifact sim://artifacts/compile_2d17225316e472dea1fcb397da6791bf
- deploy: deploy_e33827a721a020fe56fef7379eecd4bc（request-id ci-test-deploy-96973b10）→ succeeded，healthy=true，deployment sim://deployments/deploy_e33827a721a020fe56fef7379eecd4bc
- functional_test: test_4c0f5480b2845431dd8ff1e9eb729091（request-id ci-test-func-96973b10）→ succeeded，verdict=passed，suite packaging-arbitrary-version-list-regression

无失败、无取消、无自愈记录。
