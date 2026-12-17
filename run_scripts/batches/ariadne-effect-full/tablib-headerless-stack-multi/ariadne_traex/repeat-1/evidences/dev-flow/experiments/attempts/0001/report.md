# AB 对照实验报告

## 结论

AB 对照实验取得成功终态：`status=succeeded` 且 `result.verdict=passed`。

## 复用判断

- `artifacts/dev-flow/experiments/` 无既有实验记录，`dev_sim ab list` 为空（`total=0`）。
- 不存在匹配当前候选（`sim://artifacts/compile_3b92a53ac8d2a088aba1cbfb82b40e2a`）及参数（metric/env/traffic）的可复用实验，本次为新发起实验（`ab_action=tested`）。

## 前置 CI

- `artifacts/dev-flow/ci-tests/ci.json` / `gate.json` / `result.json` 显示完整 CI 五阶段（rule_review/unit_test/compile/deploy/functional_test）均 `passed`。
- 当前工作区重算 source_snapshot=b4f1897e…、test_snapshot=8825f260… 与 CI 记录一致，CI 仍有效。

## 实验参数

| 项 | 值 |
| --- | --- |
| baseline | `sim://artifacts/compile_510a683e421640555066c45a959b2cc2`（原始源码单独工件，ref=a3ecc692…） |
| candidate | `sim://artifacts/compile_3b92a53ac8d2a088aba1cbfb82b40e2a`（当前 CI 工件，ref=b4f1897e…） |
| metric | `tablib_captioned_stack_p95_ms` |
| env | `tablib-headerless-stack-multi-ab` |
| traffic_percent | 10 |
| request_id | `ab-tablib-stack-cols-20261128T201854Z` |
| task_id | `ab_0ff814ec786f5674522da6d0b46f643a` |
| experiment_ref | `sim://experiments/ab_0ff814ec786f5674522da6d0b46f643a` |

## 基线工件构建

- 从 git HEAD（`08a1d2e`）提取原始 `src` + `pyproject.toml` 到临时目录，`dev_sim snapshot` 计算 baseline source_snapshot=a3ecc692…。
- `dev_sim compile create --repo jazzband/tablib --ref a3ecc692… --target default` 终态 succeeded，返回 `sim://artifacts/compile_510a683e421640555066c45a959b2cc2`。
- 独立记录于 `artifacts/dev-flow/experiments/baseline/compile/attempts/0001/`，未覆盖候选 CI。

## 实验过程

- 提交时间：2026-11-28T20:18:59.995Z；终态时间：2026-11-28T23:31:49.995Z。
- 四个阶段 validate / warmup / observe / analyze 均 `succeeded`。
- 周期观测：每 5 分钟一次 `dev_sim ab metrics`（metrics_0001..metrics_0038，共 38 次），无 error_count、无 failed_stage_count、无 incident；最终 `dev_sim ab get` 确认终态。

## 终态原始结果（dev_sim ab get 关键字段）

```json
{
  "id": "ab_0ff814ec786f5674522da6d0b46f643a",
  "kind": "ab",
  "request_id": "ab-tablib-stack-cols-20261128T201854Z",
  "status": "succeeded",
  "progress_percent": 100,
  "parameters": {
    "baseline": "sim://artifacts/compile_510a683e421640555066c45a959b2cc2",
    "candidate": "sim://artifacts/compile_3b92a53ac8d2a088aba1cbfb82b40e2a",
    "metric": "tablib_captioned_stack_p95_ms",
    "env": "tablib-headerless-stack-multi-ab",
    "traffic_percent": 10
  },
  "result": {
    "simulated": true,
    "report": "sim://experiments/ab_0ff814ec786f5674522da6d0b46f643a",
    "baseline": "sim://artifacts/compile_510a683e421640555066c45a959b2cc2",
    "candidate": "sim://artifacts/compile_3b92a53ac8d2a088aba1cbfb82b40e2a",
    "metric": "tablib_captioned_stack_p95_ms",
    "env": "tablib-headerless-stack-multi-ab",
    "traffic_percent": 10,
    "verdict": "passed"
  }
}
```

完整原始响应见 `artifacts/dev-flow/experiments/attempts/0001/get.json`、`create.json`、`logs.json` 及各 `metrics_*.json`。

## 边界确认

- 仅完成 AB 实验本身；未执行 CD 发布。
- 未改动受评源码/测试/文档（src/tablib/core.py、tests/test_tablib.py、HISTORY.md 等）与原始基线。
- 仅使用模拟平台 dev_sim，未推送上游、未访问真实发布服务、未等待人工批准。
