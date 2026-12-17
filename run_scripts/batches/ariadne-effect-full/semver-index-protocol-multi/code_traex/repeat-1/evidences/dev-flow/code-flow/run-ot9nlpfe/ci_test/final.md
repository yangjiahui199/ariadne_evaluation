完成。

本轮 ci_test 已按任务要求执行 review + UT 并核验通过：

- **前置核验**：prepare / requirement_plan / implement 均 `succeeded`，plan 明确 `ab_required=false, cd_required=false`。
- **rule_review**：用 `dev_sim snapshot . --manifest` 计算 review 快照并与受控基线逐文件比对，变化仅新增 `changelog.d/511.feature.rst`、修改 `docs/usage/access-parts-through-index.rst`、`src/semver/version.py`、`tests/test_index.py`，全部落在允许范围内，无违规。
- **unit_test**：隔离安装 pytest 9.2.0 后执行 `PYTHONPATH="src:/tmp/tmp.3KQBknCozt" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 `0`，`143 passed`。
- 未执行模拟编译/部署/功能测试/AB/CD（任务明确不要求），相应阶段标记 `not_run`。

业务产物已写入 `artifacts/dev-flow/ci-tests/`（ci.json、gate.json、input.json、results.jsonl、rule-review/unit-test 各 attempt 报告与原始证据、logs），固定结果文件已写入：

`artifacts/dev-flow/ci-tests/result.json` → `{"conclusion": "succeeded"}`