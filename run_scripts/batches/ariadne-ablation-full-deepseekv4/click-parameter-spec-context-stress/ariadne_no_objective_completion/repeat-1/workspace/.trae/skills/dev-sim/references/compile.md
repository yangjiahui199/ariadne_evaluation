# 代码编译

使用 `compile` 提交构建任务。必填 `--repo`、`--ref`；可选 `--target`，默认 `default`。使用任务指定的仓库和源码引用。

```bash
dev_sim compile create --repo demo/service --ref main --target server --request-id compile-example --json
```

阶段为 checkout、dependencies、compile、package。按通用任务文档使用 `compile status/progress/get/logs/list/cancel`。

成功时 `get.result.artifact` 给出工件引用，同时返回 repo/ref/target。后续部署或发布需要该工件时，原样传递这个引用。

失败时 `error.code=BUILD_FAILED`，在 compile 阶段报告编译错误，后续 package 阶段 skipped。查看 `get.error` 和 `logs`；需要重试时使用新的 request-id。
