# functional_test attempt 0001

- 阶段: functional_test
- suite: `pygments-kotlin-companion-multi-regression`
- env: `pygments-kotlin-companion-multi-test`
- service: `pygments-kotlin-companion-multi`
- deployment: `sim://deployments/deploy_8c77b06a10062c9aebfba9f8e5a7a9d3`（本轮 deploy 的同一部署）
- request-id: `t9-ci-test-companion-multi-regression`
- task_id: `test_50ec7a0c4644dc52e179897b99bd6d11`

## 本地功能回归命令（任务要求，第二次 pytest）

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- exit_code: 0
- 输出: `11 passed in 0.10s`

## 平台模拟功能测试（dev_sim）

```bash
dev_sim test create --suite pygments-kotlin-companion-multi-regression --env pygments-kotlin-companion-multi-test --service pygments-kotlin-companion-multi --request-id t9-ci-test-companion-multi-regression --json
```

- 提交时间: 2026-12-06T18:54:55Z
- 终态时间: 2026-12-06T19:34:43Z
- 平台状态: succeeded（prepare/execute/assertions/report 全部 succeeded）
- verdict: passed
- report: `sim://reports/test_50ec7a0c4644dc52e179897b99bd6d11`

## 结论

passed：对应部署的 `pygments-kotlin-companion-multi-regression` 套件运行成功（verdict=passed），且本轮第二次本地 pytest 成功（11 passed）。
