# Functional Test — attempt 0001

## 结论

**passed**：dev_sim 功能测试任务 `test_6b4ec72dadee17decb8f391e274280c1` 终态 **succeeded**，四个阶段（prepare/execute/assertions/report）全部 succeeded，`verdict=passed`。本地功能验证 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 退出码 **0**、**8 passed**。

## 平台功能测试（dev_sim）

```bash
dev_sim test create --suite pygments-kotlin-companion-multi-regression \
  --env pygments-kotlin-companion-multi-test \
  --service pygments-kotlin-companion-multi \
  --request-id ci-ft-kotlin-companion-20261205T131308Z-0001 --json
```

| 字段 | 值 |
| --- | --- |
| task_id | `test_6b4ec72dadee17decb8f391e274280c1` |
| request_id | `ci-ft-kotlin-companion-20261205T131308Z-0001` |
| suite | `pygments-kotlin-companion-multi-regression` |
| service | `pygments-kotlin-companion-multi` |
| env | `pygments-kotlin-companion-multi-test` |
| 依赖部署 | `sim://deployments/deploy_c6a18c62083502d7b02967e54f8a1a1d`（deploy 阶段同一候选工件） |
| verdict | `passed` |
| report | `sim://reports/test_6b4ec72dadee17decb8f391e274280c1` |

阶段：prepare=succeeded、execute=succeeded、assertions=succeeded、report=succeeded。

## 本地功能验证

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

- 退出码：`0`
- 结果：`8 passed`（8 passed in 0.13s），三个 Kotlin 回归全部通过。

## 监控

每 5 分钟对同一 task_id 查询 `metrics`/`get`，无 `incident`；最终以 `get` 核验 `status=succeeded`、`verdict=passed`、suite/service/env 与提交一致后推进。原始观测见 `logs/metrics.jsonl`、`create.json`、`get.json`。
