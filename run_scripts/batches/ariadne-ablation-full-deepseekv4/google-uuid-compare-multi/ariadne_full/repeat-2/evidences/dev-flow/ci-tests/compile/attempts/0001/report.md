# compile 报告（attempt 0001）

## 提交参数

- repo：`google/uuid`
- ref（source_snapshot）：`67ec55c26ab352da04cc3d6e3907ffc1da1d0267211d9352269fb78c1bce637d`
- target：`default`
- request-id：`ci-full-compile-0001`
- task id：`compile_7d77823eb06e4bf681461e9544363d5f`

## 终态

- 状态：`succeeded`
- 进度：`100%`
- 阶段：checkout / dependencies / compile / package 全部 succeeded
- 工件（artifact）：`sim://artifacts/compile_7d77823eb06e4bf681461e9544363d5f`
- error：`null`

## 本地构建命令

任务要求本地命令 `go build ./...`（三连命令之一），执行结果：

- 命令：`go build ./...`
- 退出码：`0`
- 结果：无输出（构建成功）

## 监控

按每 5 分钟周期查询 metrics（见 `metrics/0001.json` .. `0009.json`），无 error_metrics 故障，incident 始终为 null；终态以 `get` 核验为 succeeded 并返回 artifact。

## 结论

**compile: passed**（dev_sim compile succeeded，返回有效 artifact；本地 `go build ./...` 退出码 0）。
