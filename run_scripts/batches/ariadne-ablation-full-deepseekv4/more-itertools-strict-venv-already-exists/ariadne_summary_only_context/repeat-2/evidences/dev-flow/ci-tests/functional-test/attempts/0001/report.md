# functional_test 报告（attempt 0001）

- 结论：passed
- dev_sim test：
  - task_id：`test_0dfdc0b548a1f5c4da0d3ccfd8ff8332`
  - request_id：`split-into-strict-ci-test-0001`
  - suite：`more-itertools-strict-venv-already-exists-strict-regression`
  - env：`more-itertools-strict-venv-already-exists-test`
  - service：`more-itertools-strict-venv-already-exists`
  - deployment：`sim://deployments/deploy_406fcf1105cb07327d503cb777f6216d`
  - 终态：succeeded（prepare/execute/assertions/report 四阶段 succeeded）
  - report：`sim://reports/test_0dfdc0b548a1f5c4da0d3ccfd8ff8332`
  - verdict：passed

## 真实功能回归

- 命令：`.venv-test/bin/python -m unittest discover -s tests -v`
- 退出码：0
- 结果：Ran 836 tests — OK (skipped=1)
- 完整输出：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/unittest.log`
