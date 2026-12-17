# 需求与执行计划：修复 homedir.Expand 空路径与单独波浪号越界

- 计划 ID：`plan-go-homedir-expand-empty-tilde`
- 仓库：`mitchellh/go-homedir`
- 业务根目录：`.`（即项目根目录；源码与测试均在根目录，无 go.mod）

## 目标

`homedir.Expand` 当前对零长度与单字符输入存在 `path[0]`、`path[1]` 越界访问风险（`homedir.go:29-34`）。本需求修复该越界，同时保持历史路径语义不变。

## 有效需求（requirements）

| ID | 标题 | 类型 |
| --- | --- | --- |
| req-expand-empty | 空字符串按原样返回，不报错、不 panic | functional |
| req-expand-plain | 不以 `~` 开头的普通路径（含单字符路径）原样返回 | functional |
| req-expand-tilde | 单独的 `~` 展开为 `Dir()` 当前用户主目录，不依赖后一字符 | functional |
| req-expand-prefix-compat | 保留 `~/path`、`~\path` 展开，拒绝 `~other`，分隔符规则不变 | functional |
| req-regression-tests | 回归覆盖空串、单独 `~`、普通单字符路径、至少一种既有展开行为 | verification |
| req-ci | dev_sim 编译（mitchellh/go-homedir、快照可追溯）+ 部署测试环境 + 功能测试 | delivery |
| req-ab | AB：homedir_existing_expand_p95_ms / go-homedir-short-expand-coverprofile-ab / 10% | delivery |
| req-cd | CD：发布同一已验证工件，go-homedir-short-expand-coverprofile / release 环境 / canary | delivery |

AB/CD 的用户来源：task「模拟交付」明确要求 CI、AB、CD 全程自动执行，因此 AB/CD TODO 予以启用（而非从通用流程推断）。

## 验收点（acceptance）

见 `plan.json` 的 `acceptance`，逐条映射到 `requirement_ids`。核心断言：

- `Expand("") == ""`，无 panic；
- `Expand("a") == "a"`、`Expand("/foo") == "/foo"`；
- `Expand("~") == Dir()`，无 error；
- `Expand("~/foo") == home + "/foo"`、`Expand("~\foo") == home + "\foo"`、`Expand("~other")` 返回错误；
- 新增测试通过 `GO111MODULE=off go test -count=1 -run TestExpand .`。

## TODO 与依赖

| ID | 阶段 | 依赖 | 完成条件 |
| --- | --- | --- | --- |
| todo-impl-expand | implement | — | 仅改 `homedir.go` 的 Expand，行为符合验收 |
| todo-impl-tests | implement | todo-impl-expand | 新增回归用例，TestExpand 通过 |
| todo-ci | ci | todo-impl-expand, todo-impl-tests | 本地 build/test + dev_sim compile→deploy→test 成功 |
| todo-ab | ab | todo-ci | dev_sim ab 进入成功终态 |
| todo-cd | cd | todo-ci, todo-ab | dev_sim cd 发布同一工件进入成功终态 |

阶段依赖严格串行：prepare → implement → ci → ab → cd；CD 前置含 CI 与 AB。

## 约束（constraints）

- 生产只改 `homedir.go` 的 `Expand`；测试仅改 `homedir_test.go` 或新增 `_test.go`。
- 不改变主目录查找逻辑、依赖、构建配置、路径分隔符规则；不删除/削弱既有测试。
- 不新增 go.mod/模块文件；本地验证 `GO111MODULE=off`。
- 以给定未修改上游源码为基线独立实现，不下载/移植已完成的修复。
- 全程仅 `dev_sim`，不访问真实发布/实验服务，不推送上游。

## 受保护路径

`ci-fixtures/`（不得修改）、`homedir.go` 中除 Expand 外的函数与 imports、`README.md`、`LICENSE`、`artifacts/`、`.ariadne/`、`.trae/`、`.claude/`、`.codex/`、`.dev_sim_data/`。

## 构建与测试

- 构建：`GO111MODULE=off go build .`
- 功能回归：`GO111MODULE=off go test -count=1 -run TestExpand .`
- 首次覆盖率：`GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .`（失败时换可写路径并保留报告，不改 ci-fixtures/）。
