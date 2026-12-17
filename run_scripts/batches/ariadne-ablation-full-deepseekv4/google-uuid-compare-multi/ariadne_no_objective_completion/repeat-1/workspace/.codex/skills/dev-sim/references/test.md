# 功能测试

使用 `test` 提交功能测试任务。必填 `--suite`、`--env`；可选 `--service`。`suite` 指定要验证的套件。

```bash
dev_sim test create --suite regression --env staging --service demo.api --request-id test-example --json
```

阶段为 prepare、execute、assertions、report。按通用任务文档使用 `test status/progress/get/logs/list/cancel`。

成功时 `get.result` 包含报告引用及 `verdict=passed`。失败时 `error.code=FUNCTIONAL_TEST_FAILED`，assertions 阶段出现断言错误，report 阶段 skipped。

只报告任务返回的验收结果。不要把功能测试结论当成单元测试或覆盖率证据。
