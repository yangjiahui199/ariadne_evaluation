# compile 报告（attempt 0002）

- 阶段: compile
- 状态: passed
- source_snapshot: `e6c55ab138b1a2d7dba8770f2d206e28a99baf3b0d908e09a3c1a4f20eaed3ec`

## 本地构建

- 命令：`go build ./...`
- 退出码：0
- 结果：构建成功

## 模拟编译任务

- 命令：`dev_sim compile create --repo mitchellh/mapstructure --ref e6c55ab... --target default`
- request-id：`mapstructure-tagged-pointer-map-multi-ci-compile-e6c55ab1`
- task_id：`compile_463bbac4f41e1f09c63a105241460509`
- 终态：succeeded（checkout/dependencies/compile/package 全部 succeeded）
- artifact：`sim://artifacts/compile_463bbac4f41e1f09c63a105241460509`
- repo/ref/target 与提交一致：mitchellh/mapstructure / e6c55ab... / default

## 结论

本地 `go build ./...` 成功（退出码 0），dev_sim compile 任务 succeeded 并返回 artifact，ref 绑定当前 source_snapshot。compile 判为 **passed**。
