# Compile 报告（attempts/0001）

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`（`artifacts/dev-flow/requirement-plans/plan.json`）
- source 快照：`f5a7193a82bb87aa591ed7ff280d93e31e9b14bf92cb6101ae721077527f96aa`
- 快照生成时间：2026-12-05T10:15:11Z

## 本地构建（local_build_required=true）

- 命令：`go build ./...`
- 退出码：`0`
- 输出：无（成功无输出）

## dev_sim 模拟编译

- 命令：`dev_sim compile create --repo fatih/color --ref f5a7193a82bb87aa591ed7ff280d93e31e9b14bf92cb6101ae721077527f96aa --request-id ci-compile-f5a7193a --json`
- request-id：`ci-compile-f5a7193a`
- task-id：`compile_f6c2b680b8dc7e4dde97f49c0413506b`
- 终态：`succeeded`（progress 100，四个阶段 checkout/dependencies/compile/package 均 succeeded）
- artifact：`sim://artifacts/compile_f6c2b680b8dc7e4dde97f49c0413506b`
- repo/ref/target：`fatih/color` / `f5a7193a…` / `default`（与提交一致）

## 证据

- `create.json`：compile create 原始响应
- `get.json`：compile get 终态原始响应（succeeded + artifact）
- `local-build.txt`：`go build ./...` 输出与退出码 0
- 监控记录：见 `../../logs/`（每轮 metrics 观测）
