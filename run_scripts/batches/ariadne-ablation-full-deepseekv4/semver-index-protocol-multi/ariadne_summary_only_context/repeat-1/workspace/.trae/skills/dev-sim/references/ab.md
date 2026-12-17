# AB 验证

使用 `ab` 提交实验验证任务。必填 `--baseline`、`--candidate`、`--metric`、`--env`；baseline 与 candidate 必须不同。可选 `--traffic-percent`，默认 10，必须大于 0 且不超过 100。

```bash
dev_sim ab create --baseline artifact-v1 --candidate artifact-v2 --metric p99_latency --env experiment --traffic-percent 10 --request-id ab-example --json
```

阶段为 validate、warmup、observe、analyze。按通用任务文档使用 `ab status/progress/get/logs/list/cancel`。

成功时 `get.result` 包含报告引用、实验输入和 `verdict=passed`。失败时 `error.code=AB_VALIDATION_FAILED`，日志包含候选版本未通过 guardrail。

只报告结果中有证据支持的结论；不要推断未报告的收益或显著性。仅当下一步已获授权且前置门禁通过时才继续；否则报告当前结果或阻塞原因，不询问是否追加实验或发布。
