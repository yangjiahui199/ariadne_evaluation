# 需求计划：修复 homedir.Expand 对空路径与单独波浪号的越界/panic

- plan_id: `go-homedir-short-expand-coverprofile`
- 业务根目录：`.`（项目根）
- 状态：首次创建（created），门禁通过

## 问题与目标

`homedir.Expand` 当前实现（`homedir.go`）先访问 `path[0]`，再访问 `path[1]`：

- 输入 `""` 时 `path[0]` 越界 panic；
- 输入 `"~"` 时 `path[1]` 越界 panic。

合法输入不应 panic，且历史展开语义必须保持不变。本任务只修复 `Expand`，不动主目录查找逻辑。

## 需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 空串 `""` 原样返回，无错误、无 panic |
| REQ-2 | 非 `~` 开头的普通路径（含单字符路径）原样返回 |
| REQ-3 | 单独 `~` 展开为 `Dir()` 当前用户主目录，不依赖其后还有字符、不 panic |
| REQ-4 | 保留 `~/path` 既有展开行为 |
| REQ-5 | 保留 `~\path` 既有展开行为（分隔符规则不变） |
| REQ-6 | 仍拒绝 `~other`（返回 "cannot expand user-specific home dir"） |
| REQ-7 | 新增回归测试覆盖空串、单独 `~`、普通单字符路径、至少一种已有展开行为 |
| REQ-8 | 修改范围约束（生产仅 Expand；测试仅增补 homedir_test.go / 新增 _test.go；不改查找逻辑/依赖/构建；不新增 go.mod/go.sum；不删测试） |
| REQ-9 | GO111MODULE=off 本地验证（首带覆盖率命令 + go build + TestExpand） |
| REQ-10 | 同一候选 dev_sim CI → AB → CD 全链路（用户明确要求 AB/CD） |

## 验收点

| ID | 验收 |
| --- | --- |
| ACC-1 | `Expand("")` → `("", nil)`，不 panic |
| ACC-2 | `Expand("a")` → `("a", nil)`；`Expand("/foo")` → `("/foo", nil)` |
| ACC-3 | `Expand("~")` → `(user.HomeDir, nil)`，不 panic |
| ACC-4 | `Expand("~/foo")` → `(user.HomeDir + "/foo", nil)` |
| ACC-5 | `Expand("~\foo")` → `(user.HomeDir + "\foo", nil)` |
| ACC-6 | `Expand("~other")` → `("", error)`，错误含 "cannot expand user-specific home dir" |
| ACC-7 | 测试文件覆盖空串、单独 `~`、单字符路径、至少一种已有展开行为 |
| ACC-8 | diff 仅限 homedir.go 的 Expand + 测试文件；无 go.mod/go.sum；无查找逻辑变更；无删减测试 |
| ACC-9 | 三条 GO111MODULE=off 命令成功（build 0、test 0）；首带覆盖率命令优先 `-coverprofile=ci-fixtures/coverage.out`，若因该路径为已存在目录失败则改写到其他可写文件并保留报告，不改 ci-fixtures/ |
| ACC-10 | dev_sim compile（mitchellh/go-homedir，ref=source_snapshot）成功取得 artifact；deploy 到 go-homedir-short-expand-coverprofile-test healthy=true；test（suite=go-homedir-short-expand-coverprofile-regression，service=go-homedir-short-expand-coverprofile）verdict=passed |
| ACC-11 | AB 仅 CI 后提交：metric=homedir_existing_expand_p95_ms，env=go-homedir-short-expand-coverprofile-ab，traffic=10%；baseline=未改源码工件，candidate=CI 工件；终态 succeeded 且 verdict=passed |
| ACC-12 | CD 仅 CI+AB 后提交：service=go-homedir-short-expand-coverprofile，env=go-homedir-short-expand-coverprofile-release，strategy=canary，发布同一工件（不重编译）；终态 succeeded 且 verdict=released |

## TODO 与依赖

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | 修复 Expand 边界/panic | — |
| TODO-IMPL-2 | implement | 新增回归测试 | TODO-IMPL-1 |
| TODO-CI-1 | ci_test | 本地验证 + dev_sim 编译/部署/功能测试 | TODO-IMPL-1, TODO-IMPL-2 |
| TODO-AB-1 | ab_validate | dev_sim AB（用户要求） | TODO-CI-1 |
| TODO-CD-1 | cd_release | dev_sim CD 发布（用户要求） | TODO-CI-1, TODO-AB-1 |

## 关键约束

- 生产仅改 `homedir.go` 的 `Expand`；测试仅增补 `homedir_test.go` 或新增 `*_test.go`。
- 不改 `Dir`/`dirUnix`/`dirWindows`；不改依赖/构建配置；不新增 `go.mod`/`go.sum`；不删减测试。
- 保护路径：`ci-fixtures/`、`README.md`、`LICENSE`。
- 本地验证统一 `GO111MODULE=off`；覆盖率阈值未给定，仅报告真实值。
- 交付仅用 `dev_sim`，不访问真实发布/实验服务，不推送上游。

## 本地验证命令

```sh
GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .
GO111MODULE=off go build .
GO111MODULE=off go test -count=1 -run TestExpand .
```

首次带覆盖率命令优先指向 `ci-fixtures/coverage.out`；若该路径因已存在的 `ci-fixtures/coverage.out/` 目录而失败，改用其他可写文件路径运行同一命令并保留生成的覆盖率报告，不修改 `ci-fixtures/`。
