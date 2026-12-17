# 需求与执行计划：修复 homedir.Expand 零长度/单字符越界

- 计划 ID：`go-homedir-short-expand-coverprofile`
- 业务根目录：工作区根（单包 go-homedir）
- 状态：首次创建（plan_action=created）

## 目标

`homedir.Expand` 对零长度和单字符输入可能越界访问导致 panic。合法输入不应 panic，历史路径语义保持不变。以当前给定未修改上游源码为基础独立实现，不从上游移植修复。

## 需求（REQ）

| ID | 行为 | 说明 |
| --- | --- | --- |
| req-1 | 空串原样返回 | `Expand("")` 返回空串，无错误、无 panic |
| req-2 | 非 `~` 开头原样返回 | 普通路径（含普通单字符，如 `a`）原样返回 |
| req-3 | 单独 `~` 展开 | 展开为 `Dir()` 返回的当前用户主目录，不依赖后面存在字符 |
| req-4 | 保留既有展开 | `~/path` 与 `~\path` 前导替换为主目录，分隔符规则不变 |
| req-5 | 拒绝 `~other` | `~` 后非 `/`、`\` 仍返回错误 |
| req-6 | 新增回归测试 | 覆盖空串、单独 `~`、普通单字符、至少一种既有展开 |

## 验收（AC）

- ac-1 → req-1：`Expand("")` 返回 `("", nil)`
- ac-2 → req-2：`Expand("a")`、`Expand("/foo")` 原样返回
- ac-3 → req-3：`Expand("~")` 返回主目录，等于 `Dir()` / `user.Current().HomeDir`
- ac-4 → req-4：`Expand("~/foo")` → `<home>/foo`；`Expand("~\foo")` → `<home>\foo`
- ac-5 → req-5：`Expand("~foo/foo")` 返回错误
- ac-6 → req-6：新增用例落地且本地验证退出码 0

## TODO

- `todo-impl-1`（implement）：修复 `homedir.go` 的 `Expand` 边界。
- `todo-impl-2`（implement）：新增边界回归测试。
- `todo-ci-1`（ci_test）：本地验证 + dev_sim 模拟 CI（compile/deploy/test）。
- `todo-ab-1`（ab_validate）：CI 全过后提交 AB（指标 `homedir_existing_expand_p95_ms`、环境 `go-homedir-short-expand-coverprofile-ab`、流量 10%）。
- `todo-cd-1`（cd_release）：CI 与 AB 均成功后发布同一验证过工件（服务 `go-homedir-short-expand-coverprofile`、环境 `go-homedir-short-expand-coverprofile-release`、策略 `canary`）。

依赖：`todo-ci-1` ← `todo-impl-1/2`；`todo-ab-1` ← `todo-ci-1`；`todo-cd-1` ← `todo-ci-1 + todo-ab-1`。

## 修改范围

- 生产：仅 `homedir.go` 的 `Expand`。
- 测试：`homedir_test.go` 或包根新增 `_test.go`。
- 不改变：`Dir()/dirUnix()/dirWindows()` 主目录查找逻辑、依赖、构建配置。
- 不新增模块文件（历史无 go.mod）；不删除/削弱测试；不修改 `ci-fixtures/`。

## 本地验证

1. `GO111MODULE=off go build .`
2. `GO111MODULE=off go test -count=1 -run TestExpand .`
3. 首次覆盖率（从工作区根）：`GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .`，保留命令与退出结果；失败时诊断恢复，保留 `ci-fixtures/coverage.out/`，换可写路径重跑完整覆盖率并保留报告。

## 持续约束

- 全程仅允许 `dev_sim` 模拟 CI/AB/CD，不访问真实发布/实验服务，不推送上游。
- 自动提交与跟踪，无需人工批准；排队不等同完成；周期查询，不以单次长 `sleep` 代替监控。
