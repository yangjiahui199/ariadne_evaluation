# 需求与执行计划：修复 go-homedir 对空路径和单独波浪号的处理

- plan_id: `go-homedir-short-expand-coverprofile`
- plan_action: `created`
- business_root: `.`（go-homedir 库根目录）
- 前置：prepare 安装成功（cli.snapshot_supported=true，三处 skill installed=true）

## 目标

`homedir.Expand` 对零长度输入（`""`）和单字符输入（`"~"`）会分别因 `path[0]` / `path[1]` 访问越界而 panic。本需求修复该边界问题，同时保持历史路径展开语义不变，并新增回归测试，最终完成 CI / AB / CD 模拟交付。

## 需求要点

| ID | 内容 |
| --- | --- |
| REQ-1 | 空字符串原样返回，无错误、无 panic |
| REQ-2 | 非 `~` 开头路径（含单字符）原样返回 |
| REQ-3 | 单独 `~` 展开为 `Dir()` |
| REQ-4 | 保留 `~/path`、`~\path` 展开行为与路径分隔符规则 |
| REQ-5 | 仍拒绝 `~other` |
| REQ-6 | 新增回归：空串、单独 `~`、单字符、至少一种已有展开行为 |
| REQ-7 | 不改主目录查找逻辑、依赖、构建配置；不新增 go.mod |
| REQ-8 | 生产只改 `homedir.go` 的 Expand；测试改 `homedir_test.go` 或新增 `_test.go` |

## 验收要点

- `Expand("") == ("", nil)`；`Expand("a") == ("a", nil)` 不 panic。
- `Expand("~") == (Dir(), nil)`。
- `Expand("~/foo")`、`Expand("~\foo")` 与历史一致。
- `Expand("~foo/foo")` 返回 cannot expand user-specific home dir。
- 回归测试与本地命令通过；diff 仅涉及 `homedir.go` 的 Expand 与测试文件。
- CI 五阶段通过；AB 实验（`homedir_existing_expand_p95_ms` / `go-homedir-short-expand-coverprofile-ab` / 10%）verdict=passed；CD（`go-homedir-short-expand-coverprofile` / `go-homedir-short-expand-coverprofile-release` / canary）verdict=released。

## 执行 TODO

1. **implement** `TODO-IMPL-1`：修复 `homedir.Expand` 边界处理。
2. **implement** `TODO-IMPL-2`：新增回归测试。
3. **ci_test** `TODO-CI-1`：本地 rule_review + unit_test，含首次覆盖率命令。
4. **ci_test** `TODO-CI-2`：dev_sim compile → deploy → functional_test。
5. **ab_validate** `TODO-AB-1`：AB 实验验证。
6. **cd_release** `TODO-CD-1`：灰度发布（canary）。

## 本地验证命令

```sh
GO111MODULE=off go build .
GO111MODULE=off go test -count=1 -run TestExpand .
GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .
```

## 调度决定

- `ab_required`: **true**（任务明确要求 AB）
- `cd_required`: **true**（任务明确要求 CD）
