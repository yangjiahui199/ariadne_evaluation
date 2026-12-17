# compile 报告（attempt 0001）

## 本地构建

- 命令：`go build ./...`
- 工作目录：项目根目录
- 工具链：go1.24.4 linux/amd64
- 退出码：`0`（无输出，构建成功）
- 原始输出：`artifacts/dev-flow/ci-tests/compile/attempts/0001/go-build.log`

## dev_sim 模拟编译（平台任务）

- request-id：`mapstructure-ci-compile-0001`
- task ID：`compile_bb1073cbd0294e301fb899037406207b`
- 参数：`repo=github.com/mitchellh/mapstructure`、`ref=3dc541fd8ed0c80ffd664a6efb70ce492952dc6182fe54ce83cc93c5404f1362`、`target=default`
- 终态：`succeeded`（get 核验，progress 100%，四阶段 checkout/dependencies/compile/package 全部 succeeded）
- 候选工件：`sim://artifacts/compile_bb1073cbd0294e301fb899037406207b`

## 结论

本地 `go build ./...` 退出码 0；`dev_sim compile` 取得 succeeded 与候选 artifact，repo/ref/target
与实际源码一致。**compile 通过。**
