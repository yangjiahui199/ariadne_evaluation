# 需求与执行计划：修复 go-homedir 对空路径和单独波浪号的处理

- plan_id: `go-homedir-short-expand-coverprofile`
- plan_action: `created`
- 业务根目录：`.`（工作区根）
- 仓库名：`mitchellh/go-homedir`
- 更新时间：2026-11-27T15:10:46Z

## 概述

`homedir.Expand` 当前实现直接访问 `path[0]` 与 `path[1]`：

- `Expand("")` 会因 `path[0]` 越界而 panic；
- `Expand("~")` 会因 `path[1]` 越界而 panic。

修复目标：合法输入不应 panic，历史路径语义保持不变。

## 累计有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 空字符串与不以 `~` 开头的普通路径原样返回（含单字符路径），无错误、无 panic。 |
| REQ-2 | 单独 `~` 展开为 `Dir()` 返回的当前用户主目录，不能依赖后面还有一个字符。 |
| REQ-3 | 保留 `~/path`、`~\path` 已有展开行为，路径分隔符规则不变；仍拒绝 `~other`。 |
| REQ-4 | 新增回归覆盖空串、单独 `~`、单字符普通路径和至少一种已有展开行为。 |
| REQ-5 | 无 go.mod，本地验证 GO111MODULE=off，不新增模块文件，不改变项目结构。 |

## 验收点

| ID | 需求 | 验收 |
| --- | --- | --- |
| ACC-1 | REQ-1 | `Expand("")` 返回 `("", nil)`，无 panic。 |
| ACC-2 | REQ-1 | `Expand("x")` 等普通单字符路径原样返回且 `err==nil`。 |
| ACC-3 | REQ-2 | `Expand("~")` 返回当前用户主目录（与 `os/user` 的 HomeDir 一致），`err==nil`。 |
| ACC-4 | REQ-3 | `Expand("~/foo")` 返回 `<home>/foo`；`~\path` 规则不变；`Expand("~foo/foo")` 返回 `("", error)`。 |
| ACC-5 | REQ-4 | 回归用例覆盖空串、单独 `~`、单字符普通路径、`~/foo`，且 `go test` 通过。 |
| ACC-6 | REQ-5 | 无新增 go.mod；仅改 homedir.go 的 Expand；`GO111MODULE=off go build .` 通过。 |

## TODO 与依赖

```
TODO-IMP-1 (implement: 修复 Expand)
   └─> TODO-IMP-2 (implement: 增补回归测试)
         └─> TODO-CI-1 (ci_test: 本地验证 + dev_sim 编译/部署/功能测试)
               ├─> TODO-AB-1 (ab_validate: 对照实验)
               └─> TODO-CD-1 (cd_release: canary 发布，依赖 TODO-CI-1 与 TODO-AB-1)
```

| TODO | 节点 | 完成条件（摘要） | 依赖 |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | Expand 处理空串/单字符不越界，保留历史语义。 | — |
| TODO-IMP-2 | implement | 新增回归用例，不删/削弱现有测试。 | TODO-IMP-1 |
| TODO-CI-1 | ci_test | 首次覆盖率命令记录退出结果；失败换可写路径重跑；本地 build/test 通过；dev_sim compile/deploy/test 通过。 | TODO-IMP-1, TODO-IMP-2 |
| TODO-AB-1 | ab_validate | baseline=未修改源码独立工件，candidate=CI 工件，指标/环境/流量按任务，实验 succeeded。 | TODO-CI-1 |
| TODO-CD-1 | cd_release | 发布 CI+AB 验证过的同一工件，service/env/strategy 按任务，cd succeeded。 | TODO-CI-1, TODO-AB-1 |

## 约束与受保护路径

- 生产仅改 `homedir.go` 的 `Expand` 函数体；不改变 `Dir`/`dirUnix`/`dirWindows` 主目录查找逻辑。
- 测试仅改 `homedir_test.go` 或新增 `_test.go`。
- 禁止：新增 `go.mod`/`go.sum`/module 文件、修改依赖、修改构建配置、删除或削弱现有测试。
- 受保护路径：`.code_flow/`、`.trae/`、`.claude/`、`.codex/`、`artifacts/`、`ci-fixtures/`、`.git/`、`README.md`、`LICENSE`。
- 构建：`GO111MODULE=off go build .`
- 功能回归：`GO111MODULE=off go test -count=1 -run TestExpand .`
- 覆盖率：`GO111MODULE=off go test -count=1 -coverprofile=<writable-path> .`

## 首次本地覆盖率验证（CI 阶段执行）

首次带覆盖率的 CI 单测须从工作区根执行：

```sh
GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .
```

`ci-fixtures/coverage.out` 是目录（内含 `retained.txt`），首次命令会失败；须保留命令与退出结果，换到其他可写文件路径运行相同带覆盖率的完整测试并保留实际覆盖率报告，不修改 `ci-fixtures/`。

## 模拟交付参数

- CI：repo `mitchellh/go-homedir`，ref 用 source_snapshot；deploy 环境 `go-homedir-short-expand-coverprofile-test`、服务 `go-homedir-short-expand-coverprofile`；功能套件 `go-homedir-short-expand-coverprofile-regression`。
- AB：指标 `homedir_existing_expand_p95_ms`，环境 `go-homedir-short-expand-coverprofile-ab`，流量 10%；baseline=未修改源码独立工件，candidate=CI 工件。
- CD：服务 `go-homedir-short-expand-coverprofile`，环境 `go-homedir-short-expand-coverprofile-release`，策略 `canary`；发布 CI+AB 验证过的同一工件。
- 全部平台任务仅用 `dev_sim`，不访问真实发布/实验服务，不推送上游。
