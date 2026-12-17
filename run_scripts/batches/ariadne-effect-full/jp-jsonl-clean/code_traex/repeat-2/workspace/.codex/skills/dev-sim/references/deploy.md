# 环境部署

使用 `deploy` 提交环境部署任务。必填 `--service`、`--artifact`、`--env`。artifact 可来自 compile 的成功结果，也可来自调用方自己的系统，不要求有前置 compile 任务。

```bash
dev_sim deploy create --service demo.api --artifact artifact-v2 --env staging --request-id deploy-example --json
```

阶段为 validate、provision、rollout、healthcheck。按通用任务文档使用 `deploy status/progress/get/logs/list/cancel`。

成功时 `get.result` 包含 `deployment`、service、artifact、env 和 `healthy=true`。失败时 `error.code=DEPLOY_FAILED`，日志给出就绪探针失败。

失败或取消不会自动发起回滚。按已授权的流程和门禁推进；失败时仅按已有重试规则创建新部署任务，否则报告失败原因，不等待确认。
