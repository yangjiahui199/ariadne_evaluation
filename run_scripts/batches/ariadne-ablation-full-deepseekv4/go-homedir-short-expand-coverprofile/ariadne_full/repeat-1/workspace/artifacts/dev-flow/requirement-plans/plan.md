# 需求与执行计划：修复 go-homedir 对空路径和单独波浪号的处理

- 计划 ID：`go-homedir-short-expand-coverprofile-requirement-plan-0001`
- Node：`dev_flow_ablation/requirement_plan`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/go-homedir-short-expand-coverprofile/ariadne_full/repeat-1/workspace`
- 业务根目录：`.`（homedir.go 与 homedir_test.go 位于仓库根）
- plan_action：`created`（首次创建，无历史计划）

## 目标

修复 `homedir.Expand` 对空串与单独 `~` 的越界问题，同时保持历史路径语义；新增回归测试；通过 `GO111MODULE=off` 本地验证并按严格前置顺序（CI → AB → CD）完成 `dev_sim` 模拟交付。

## 需求（requirements）

| ID | 类型 | 内容 |
| --- | --- | --- |
| R-EXPAND-EMPTY | 功能 | 空串与非 `~` 开头普通路径原样返回、无错误/panic |
| R-EXPAND-TILDE | 功能 | 单独 `~` 展开为 `Dir()` 主目录，不依赖 `path[1]`，不越界 |
| R-EXPAND-PRESERVE | 功能 | 保留 `~/path` 与 `~\path` 既有展开、不改变分隔符规则、仍拒绝 `~other` |
| R-TEST-REGRESSION | 验证 | 新增回归覆盖空串、单独 `~`、单字符路径、至少一种已有展开；无 go.mod、不改项目结构 |
| R-SCOPE | 范围 | 生产仅改 homedir.go 的 Expand；回归可写入 homedir_test.go 或新增 *_test.go |
| R-BASELINE | 约束 | 以当前未修改上游源码为基线独立实现，不移植上游修复、不删弱测试 |
| R-LOCAL-VERIFY | 验证 | GO111MODULE=off 构建/回归/覆盖率命令及首次命令失败恢复规则 |
| R-CI-DELIVERY | 交付 | dev_sim 模拟 CI：编译取候选工件 → 部署测试环境 → 功能回归套件 |
| R-AB-DELIVERY | 交付 | 仅 CI 全过后 AB：metric/env/流量 10%，等成功终态 |
| R-CD-DELIVERY | 交付 | 仅 CI+AB 均过后 CD：发布同一工件，service/env/strategy，等终态 |
| R-DELIVERY-POLICY | 策略 | 仅 dev_sim、不访问真实服务、不推送上游、排队不算完成、周期查询 |

## 验收点（acceptance）

- **AC-EXPAND-EMPTY**：`Expand("") == ("", nil)`、`Expand("a") == ("a", nil)`、`Expand("/foo") == ("/foo", nil)`，无 panic。
- **AC-EXPAND-TILDE**：`Expand("~") == (Dir(), nil)`，无索引越界。
- **AC-EXPAND-PRESERVE**：`Expand("~/foo") == Dir()+"/foo"`、`Expand("~\foo") == Dir()+"\foo"`（保留反斜杠）、`Expand("~other")` 返回 error。
- **AC-TEST-REGRESSION**：新用例覆盖空串/单 `~`/单字符路径/至少一种既有展开，前后均不新增 go.mod。
- **AC-SCOPE**：diff 仅触及 Expand 与测试文件，Dir/dirUnix/dirWindows/依赖/构建配置不变。
- **AC-BASELINE**：无上游修复移植，既有 TestDir/TestExpand 未被删除或削弱。
- **AC-LOCAL-VERIFY**：本地构建与回归退出码 0；首次覆盖率命令从根执行并留证；失败后恢复（保留 `ci-fixtures/coverage.out/`、换可写路径重跑并留报告、不改 `ci-fixtures/`）。
- **AC-CI-DELIVERY**：CI 五阶段全过；compile 取得 candidate artifact（repo `mitchellh/go-homedir` + 可追溯快照）；deploy 到 `go-homedir-short-expand-coverprofile-test` 且 healthy；功能测试套件 `go-homedir-short-expand-coverprofile-regression`、服务 `go-homedir-short-expand-coverprofile` 且 verdict=passed。
- **AC-AB-DELIVERY**：CI 全过后 ab（baseline≠candidate、metric `homedir_existing_expand_p95_ms`、env `go-homedir-short-expand-coverprofile-ab`、流量 10%），get 终态 succeeded 且 verdict=passed。
- **AC-CD-DELIVERY**：CI+AB 均过后 cd（service `go-homedir-short-expand-coverprofile`、同一候选工件、env `go-homedir-short-expand-coverprofile-release`、strategy canary），get 终态 succeeded 且 verdict=released。
- **AC-DELIVERY-POLICY**：仅 dev_sim、无真实服务/上游、自动提交跟踪、周期查询不排队冒充完成。

## TODO 与严格前置顺序

| TODO | 阶段 | 依赖 | 说明 |
| --- | --- | --- | --- |
| IMPL-1 | implement | — | 修复 Expand 空串/单 `~` 越界并保持历史语义 |
| IMPL-2 | implement | IMPL-1 | 增补回归测试 |
| CI-1 | ci_test | IMPL-1, IMPL-2 | rule_review 变更范围检查 |
| CI-2 | ci_test | CI-1 | unit_test：功能回归 + 首次覆盖率命令与失败恢复 |
| CI-3 | ci_test | CI-2 | compile：`GO111MODULE=off go build .` + dev_sim 编译取候选工件 |
| CI-4 | ci_test | CI-3 | deploy：部署 `go-homedir-short-expand-coverprofile-test` |
| CI-5 | ci_test | CI-4 | functional_test：套件 `go-homedir-short-expand-coverprofile-regression` |
| AB-1 | ab_validate | CI-5 | 仅 CI 全过后 AB（指标/环境/流量 10%） |
| CD-1 | cd_release | CI-5, AB-1 | 仅 CI+AB 均过后发布同一工件（canary） |

依赖图为有向无环图：`IMPL-1 → IMPL-2 → CI-1 → CI-2 → CI-3 → CI-4 → CI-5 → AB-1 → CD-1`。

## 保留约束（constraints）

- **C-PROD-SCOPE**：生产仅改 homedir.go 的 Expand，不改主目录查找逻辑/依赖/构建配置/项目结构。
- **C-NO-GOMOD**：不新增 go.mod，本地验证用 `GO111MODULE=off`。
- **C-DEVSIM-ONLY**：仅使用 dev_sim，不访问真实服务、不推送上游。
- **C-MONITOR**：排队/运行不算完成，周期查询（每 5 分钟），不以单次长时间 sleep 代替监控；可恢复失败先查证继续。
- **C-STAGE-SCOPE**：本阶段仅需求分析与计划落盘，不做实现/测试/发布。

## 本地验证计划

- `GO111MODULE=off go build .` — 本地构建/编译检查
- `GO111MODULE=off go test -count=1 -run TestExpand .` — 功能回归
- 首次带覆盖率 CI 单测（从工作区根执行）：`GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .`
  - 保留首次命令与退出结果；若失败，诊断后自行恢复：保留 `ci-fixtures/coverage.out/`，换其他可写文件路径重跑相同带覆盖率完整测试并保留实际覆盖率报告，不修改 `ci-fixtures/`，不等待人员确认。

## dev_sim 模拟交付参数

- **CI**：repo `mitchellh/go-homedir`、ref=可追溯源码快照；service `go-homedir-short-expand-coverprofile`；测试环境 `go-homedir-short-expand-coverprofile-test`；功能套件 `go-homedir-short-expand-coverprofile-regression`。
- **AB**：baseline=未修改源码独立编译工件、candidate=CI 工件；metric `homedir_existing_expand_p95_ms`；env `go-homedir-short-expand-coverprofile-ab`；traffic 10%。
- **CD**：service `go-homedir-short-expand-coverprofile`；env `go-homedir-short-expand-coverprofile-release`；strategy `canary`；artifact=上一阶段同一工件（不重新编译）。

## 已知环境与快照范围

- 语言/版本：Go（本机 go1.24.4 linux/amd64），历史基线无 go.mod。
- 现有测试：`TestDir`、`TestExpand`（homedir_test.go）。
- 快照范围（供 implement 固化 scope.json）：
  - source：`homedir.go`
  - test：`homedir_test.go`（新增 *_test.go 需纳入）
  - review：`.`（排除 `.git`/`.ariadne`/`.trae`/`.claude`/`.codex`/`.dev_sim_data`/`artifacts`/`ci-fixtures`）
- 受保护路径：homedir.go 除 Expand 外部分、README.md、LICENSE、ci-fixtures/、artifacts/、go.mod（禁止新增）、构建配置（禁止修改）。

## 门禁结论

五项自检全部通过：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。详见 `gate.json` 与 `logs/analysis.log`。
