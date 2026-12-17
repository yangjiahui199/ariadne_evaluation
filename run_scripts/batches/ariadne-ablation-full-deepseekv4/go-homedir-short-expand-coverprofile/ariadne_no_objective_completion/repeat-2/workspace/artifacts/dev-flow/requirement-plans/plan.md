# 需求与执行计划：go-homedir Expand 越界修复

- 计划 ID：`go-homedir-expand-bounds-fix`
- plan_action：`created`（首次创建，无既有计划）
- 业务根目录：`.`（工作区根，即 go-homedir 库源码所在目录）
- 基线：当前给定的未修改上游源码；无 `go.mod`，Go 工具链 `go1.24.4` 可用，本地验证一律 `GO111MODULE=off`。

## 业务根目录与受保护路径

- 生产源码：`homedir.go`（本次仅允许改 `Expand` 函数）。
- 测试源码：`homedir_test.go`（或新增 `*_test.go`）。
- 受保护（不得修改）：`ci-fixtures/`（含 `ci-fixtures/coverage.out/` 保留目录）、`Dir()` 主目录查找逻辑、依赖与构建配置、`.ariadne/`、`.trae/`、`.claude/`、`.codex/`、`artifacts/` 流程产物。
- 已知构建/测试：无 `go.mod`；本地构建 `GO111MODULE=off go build .`；本地回归 `GO111MODULE=off go test -count=1 -run TestExpand .`；带覆盖率测试 `GO111MODULE=off go test -count=1 -coverprofile=<file> .`。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 修复 `homedir.Expand` 越界访问：空串、单独 `~` 不 panic；空串/非 `~` 路径原样返回；单独 `~` 展开为 `Dir()`；保留 `~/path` 与 `~\path`；拒绝 `~other`。 |
| REQ-2 | 增补回归测试覆盖空串、单独 `~`、普通单字符路径、至少一种已有展开行为；保留既有用例。 |
| REQ-3 | 生产仅改 `homedir.go` 的 `Expand`；不改 `Dir()` 查找逻辑、依赖、构建配置；`GO111MODULE=off`，不新增模块文件，不改 `ci-fixtures/`。 |
| REQ-4 | 同一候选通过本地命令与 `dev_sim` 模拟 CI 五阶段（review/UT/compile/deploy/functional）。 |
| REQ-5 | 用户明确要求 AB：指标 `homedir_existing_expand_p95_ms`、环境 `go-homedir-short-expand-coverprofile-ab`、流量 10%。 |
| REQ-6 | 用户明确要求 CD：服务 `go-homedir-short-expand-coverprofile`、环境 `go-homedir-short-expand-coverprofile-release`、策略 `canary`。 |

## 验收标准（摘要）

- ACC-1..ACC-5：`Expand` 边界与历史语义（空串、非 `~`、单独 `~`、`~/path`、`~\path`、`~other`）。
- ACC-6：回归测试覆盖并真实通过。
- ACC-7：仅允许范围内的代码变更。
- ACC-8：模拟 CI 五阶段通过，本地覆盖率/构建/功能回归命令成功。
- ACC-9：AB 使用指定 metric/env/traffic 且 `verdict=passed`。
- ACC-10：CD 使用指定 service/env/strategy 且 `verdict=released`，工件与 CI/AB 同一候选。

## TODO 与依赖

| TODO | Node | 依赖 | 要点 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | — | 修改 `homedir.go` 的 `Expand`，修复越界并保持语义。 |
| TODO-IMPL-2 | implement | TODO-IMPL-1 | 增补回归测试。 |
| TODO-CI-1 | ci_test | TODO-IMPL-1, TODO-IMPL-2 | 五阶段验证；本地命令 + `dev_sim` compile/deploy/test。 |
| TODO-AB-1 | ab_validate | TODO-CI-1 | AB 对照实验。 |
| TODO-CD-1 | cd_release | TODO-CI-1, TODO-AB-1 | 发布同一候选工件。 |

关键参数：

- CI 本地覆盖率首命令：`GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .`；失败时保留 `ci-fixtures/coverage.out/`、改用其他可写路径，保留报告，不改 `ci-fixtures/`。
- CI 构建：`GO111MODULE=off go build .`；功能回归：`GO111MODULE=off go test -count=1 -run TestExpand .`；覆盖率无显式阈值，报告真实值。
- compile：repo `mitchellh/go-homedir`，ref=实际 source_snapshot；deploy：service `go-homedir-short-expand-coverprofile`、env `go-homedir-short-expand-coverprofile-test`；functional：suite `go-homedir-short-expand-coverprofile-regression`、service `go-homedir-short-expand-coverprofile`、env test。
- AB：metric `homedir_existing_expand_p95_ms`、env `go-homedir-short-expand-coverprofile-ab`、traffic 10%；baseline=给定未修改源码独立编译工件，candidate=CI 工件。
- CD：service `go-homedir-short-expand-coverprofile`、env `go-homedir-short-expand-coverprofile-release`、strategy `canary`；发布 CI/AB 验证过的同一工件。

## 边界

- 本阶段仅产出需求分析与计划，不执行实现、CI、AB、CD。
- AB/CD 均有明确用户来源（REQ-5/REQ-6），不因 CI 成功或通用能力清单推断启用。
