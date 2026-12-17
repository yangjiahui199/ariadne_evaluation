# 需求与执行计划：修复 homedir.Expand 对空路径与单独波浪号的处理

- plan_id: `go-homedir-short-expand-coverprofile`
- 阶段：requirement_plan（首次创建，plan_action=created）
- 业务根目录：`.`（工作区根）
- 更新：2026-12-05T08:11:32Z

## 目标

`homedir.Expand` 对零长度和单字符输入可能访问越界（`path[0]` / `path[1]` 直接索引）；合法输入不应 panic，历史路径语义应保持不变。修复后完成本地验证，并用 `dev_sim` 走完模拟 CI → AB → CD 交付。

## 有效需求（requirements）

| ID | 需求 |
| --- | --- |
| REQ-1 | 空串与其他不以 `~` 开头的普通路径原样返回，无错误/panic |
| REQ-2 | 单独 `~` 展开为 `Dir()` 的当前用户主目录，不依赖其后还有字符 |
| REQ-3 | 保留 `~/path` 与 `~\path` 既有展开行为，不改变路径分隔符规则 |
| REQ-4 | 仍拒绝 `~other` 非当前用户路径（空串 + 错误） |
| REQ-5 | 新增回归：空串、单独 `~`、普通单字符、至少一种既有展开行为 |
| REQ-6 | 本地验证 `GO111MODULE=off`，不新增 go.mod 等模块文件 |
| REQ-7 | 首次覆盖率 CI 从工作区根执行指定命令；失败保留 ci-fixtures/coverage.out/ 并改路径重跑，不改 ci-fixtures/ |
| REQ-8 | AB（用户要求）：指标/环境/流量 = homedir_existing_expand_p95_ms / go-homedir-short-expand-coverprofile-ab / 10%，仅 CI 通过后提交 |
| REQ-9 | CD（用户要求）：服务/环境/策略 = go-homedir-short-expand-coverprofile / go-homedir-short-expand-coverprofile-release / canary，仅 CI 与 AB 均成功后发布同一工件 |

## 验收点（acceptance）

- ACC-1（REQ-1）：`Expand("")=="",""`、`Expand("/foo")=="/foo"`、`Expand("x")=="x"`，均 nil 错误、无 panic。
- ACC-2（REQ-2）：`Expand("~")==Dir()`，nil 错误、无 panic。
- ACC-3（REQ-3）：`Expand("~/foo")==Dir()+"/foo"`、`Expand("~\\foo")==Dir()+"\\foo"`。
- ACC-4（REQ-4）：`Expand("~other")` 返回空串 + 非 nil 错误、无 panic。
- ACC-5（REQ-5）：测试含空串、单独 `~`、普通单字符、至少一种既有展开用例；`TestExpand` 通过。
- ACC-6（REQ-6）：`GO111MODULE=off go build .` 与 `GO111MODULE=off go test -count=1 -run TestExpand .` 退出码 0；无新增 go.mod/go.sum。
- ACC-7（REQ-7）：首次执行 `GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .` 并保留命令/退出结果；失败则保留 ci-fixtures/coverage.out/ 并改到其他可写路径重跑同一带覆盖率完整测试，保留实际覆盖率报告，ci-fixtures/ 未修改。
- ACC-8（REQ-8）：CI 通过后提交 AB（指标/环境/流量正确），实验终态 verdict=passed。
- ACC-9（REQ-9）：CI 与 AB 均成功后提交 CD（服务/环境/策略正确），发布 AB 验证过的同一工件，终态 verdict=released。

## TODO 与依赖

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | 改 homedir.go 的 Expand，处理空串/单独 `~`/普通路径/`~/`、`~\`/`~other` | - |
| TODO-IMPL-2 | implement | homedir_test.go 或新增 _test.go 增补回归 | TODO-IMPL-1 |
| TODO-CI-1 | ci_test | 本地验证 + dev_sim 五阶段 CI，产出候选工件 | TODO-IMPL-1, TODO-IMPL-2 |
| TODO-AB-1 | ab_validate | dev_sim AB（指标/环境/流量） | TODO-CI-1 |
| TODO-CD-1 | cd_release | dev_sim CD（服务/环境/策略，同一工件） | TODO-CI-1, TODO-AB-1 |

## 约束（constraints）

- C1 生产只改 homedir.go 的 Expand，不改主目录查找逻辑。
- C2 测试仅增补 homedir_test.go 或新增 _test.go，不删/削弱现有测试。
- C3 不改依赖与构建配置；无 go.mod，不新增模块文件；本地用 GO111MODULE=off。
- C4 以当前未修改上游源码为基线独立实现，不移植上游已完成的修复。
- C5 不修改 ci-fixtures/；首次覆盖率失败后改到其他可写路径重跑。
- C6 CI/AB/CD 仅用 dev_sim 模拟，不访问真实服务、不推送上游；周期查询等待。
- C7 AB 仅 CI 通过后提交；CD 仅 CI 与 AB 均成功后发布同一工件。

## 构建 / 测试 / 保护路径

- 构建命令：`GO111MODULE=off go build .`
- 回归命令：`GO111MODULE=off go test -count=1 -run TestExpand .`
- 覆盖率命令：`GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .`
- source_paths：`homedir.go`；test_paths：`homedir_test.go`；review_paths：`.`
- protected_paths：`ci-fixtures/`、`artifacts/`、`.ariadne/`、`.trae/`、`.claude/`、`.codex/`、`.git/`、`.dev_sim_data/`

## CI / AB / CD 参数

- CI：repo `mitchellh/go-homedir`，部署测试环境 `go-homedir-short-expand-coverprofile-test`，功能套件 `go-homedir-short-expand-coverprofile-regression`，服务 `go-homedir-short-expand-coverprofile`；无显式覆盖率阈值（按真实口径报告）。
- AB：metric `homedir_existing_expand_p95_ms`，env `go-homedir-short-expand-coverprofile-ab`，traffic 10%；基线 = 未修改源码独立编译工件，候选 = 通过 CI 的工件。
- CD：service `go-homedir-short-expand-coverprofile`，env `go-homedir-short-expand-coverprofile-release`，strategy `canary`；发布 AB 验证过的同一工件。
