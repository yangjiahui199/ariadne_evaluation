# 基线编译报告（AB baseline compile，attempt 0001）

## 目的

AB 实验的 baseline 变体需使用「给定原始源码」构建的单独工件，独立于候选 CI 工件，且不覆盖候选 CI 与原始基线记录。

## 原始源码来源

- 原始源码 = git HEAD（提交 `5ffe718c`，`Benchmark baseline`），即未改动 `Compare` 的原始 `google/uuid` 源码。
- 按统一 `source` 范围（`artifacts/dev-flow/worktree/scope.json` 的 17 个文件：dce.go/doc.go/hash.go/marshal.go/node.go/node_js.go/node_net.go/null.go/sql.go/time.go/util.go/uuid.go/version1.go/version4.go/version6.go/version7.go/go.mod）用 `git show HEAD:<path>` 提取到工作区外临时目录，再以 `dev_sim snapshot` 计算原始源码快照。
- 原始 `util.go` 不含 `Compare`（经 `git show HEAD:util.go | grep Compare` 验证为空）。

## 提交参数

- repo：`google/uuid`
- ref（原始源码 source snapshot）：`453cc99ab8a46b28e9c71f7bfb86d6c7cf6f4cbd93f7ec5956121678fda32300`
- target：`default`
- request-id：`ab-baseline-compile-0001`
- task id：`compile_decd8ec16798aacf8bf6f03ff004a9db`

## 终态

- 状态：`succeeded`，进度 `100%`，checkout/dependencies/compile/package 四阶段全部 succeeded
- 基线工件（artifact）：`sim://artifacts/compile_decd8ec16798aacf8bf6f03ff004a9db`
- error：`null`

## 监控

每 5 分钟周期查询 `dev_sim compile metrics`（0001..0008），无 error_metrics 故障、incident 始终为 null；终态以 `get` 核验为 succeeded 并返回 artifact。

## 结论

**baseline compile: succeeded**，得到与候选不同的独立基线工件。
