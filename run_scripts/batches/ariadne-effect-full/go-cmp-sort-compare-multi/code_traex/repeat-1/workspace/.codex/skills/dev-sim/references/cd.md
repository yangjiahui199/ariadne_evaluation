# CD 发布

使用 `cd` 提交产物发布任务。必填 `--service`、`--artifact`、`--env`。可选 `--strategy` 为 `canary`（默认）、`rolling` 或 `blue-green`。

```bash
dev_sim cd create --service demo.api --artifact artifact-v2 --env production --strategy canary --request-id cd-example --json
```

canary 的阶段为 preflight、canary、promote、observe；rolling 和 blue-green 会使用对应的 rollout 描述。按通用任务文档使用 `cd status/progress/get/logs/list/cancel`。

成功时 `get.result` 包含发布引用、发布输入和 `verdict=released`。失败时 `error.code=RELEASE_FAILED`，在观察阶段报告发布 guardrail 失败。

提交前确认流程要求的前置门禁已通过。任务不会自动重试或回滚；按终态报告结果并保留任务 ID 和证据。
