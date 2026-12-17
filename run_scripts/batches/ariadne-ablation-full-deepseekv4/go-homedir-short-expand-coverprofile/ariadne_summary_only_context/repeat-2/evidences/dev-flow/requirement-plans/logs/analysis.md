# requirement_plan 分析记录

## 输入与复用判断

- 无既有 `artifacts/dev-flow/requirement-plans/` 产物（首次创建），故 `plan_action=created`，`invalidated_nodes=[]`。
- 前置：`artifacts/dev-flow/prepare/installation.json` 成功（CLI 与三处 skill installed=true，cli.snapshot_supported=true），满足主线前置。

## 需求固化依据

- 读取 `homedir.go`：`Expand` 直接访问 `path[0]`/`path[1]`，空串与单独 `~` 越界 panic；`~/x`、`~\x` 走 `dir + path[1:]`，`~other` 返回既有错误。
- 读取 `homedir_test.go`：既有 `TestExpand` 仅覆盖 `/foo`、`~/foo`、`~foo/foo`，缺空串/单字符/单独 `~`/`~\path`。
- 读取 `ci-fixtures/coverage.out/retained.txt`：`ci-fixtures/coverage.out` 是受保护目录，不可作 `-coverprofile` 文件目标，故覆盖率命令失败时按 task 换可写路径重跑并保留 coverage.out，不改 `ci-fixtures/`。
- 本地只读诊断：`GO111MODULE=off go test -count=1 -run TestExpand .` 当前通过（既有用例未触达 panic 路径），bug 为潜在越界，与源码分析一致。

## 范围边界

- 本阶段仅固化需求、验收与 TODO；不执行实现、CI、AB、CD 的实际运行与验证。
- AB/CD 为用户明确要求，仅生成 TODO；执行时以 dev_sim 模拟，不访问真实平台。
