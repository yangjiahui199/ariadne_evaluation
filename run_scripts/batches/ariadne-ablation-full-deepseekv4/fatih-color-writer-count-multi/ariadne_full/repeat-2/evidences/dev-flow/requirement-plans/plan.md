# 需求计划：Color.Fprint / Color.Fprintf 修复 + 完整 CI/AB/CD

- 计划 ID：`requirement-plans/main`
- 业务根目录：`.`（Go module `github.com/fatih/color`）
- 计划动作：`updated`（本轮把验证边界从「仅 review+UT」切换为完整 CI + AB + CD，并固化范围冻结）

## 目标

### 已实现并复用（REQ-1/2/4~10，不要求重做）

`(*Color).Fprint(w, a...)` 与 `(*Color).Fprintf(w, format, a...)` 的 `n` 与 `err` 反映底层
`io.Writer` 真实写出情况：

- **成功字节计数**：启用颜色 `n = 前缀 + 正文 + 复位` 真实字节；禁用颜色 `n = 仅正文`；
  Fprintf 复杂格式与 UTF-8 多字节按字节（非 rune）计数，格式化语义不变。
- **错误处理**：传播前缀/正文/复位首个写入错误；出错 `n` 含该次局部写入字节；首错即停。
- **自动化回归**：可被 `go test` 实际发现运行，不跳过、不放松断言、不使用真实外部服务。
- **用户可见说明**：color.go 公开 GoDoc/README 文档化三项契约与兼容示例。

上述均已实现（source_snapshot `90481470...`）并通过本地 UT（语句覆盖率 87.1%），作为复用依据。

### 本轮新目标（REQ-3/REQ-11/REQ-12）

- **完整 CI（REQ-3）**：在本轮候选上执行 review、`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`、
  `go build ./...`、再次 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，仅用
  dev_sim 模拟编译 fatih/color，把同一候选工件部署到 `fatih-color-writer-count-multi-test`
  （service `fatih-color-writer-count-multi`）并运行 `fatih-color-writer-count-multi-regression` 套件。
- **AB（REQ-11）**：仅整套 CI 全部成功后提交；基线为给定原始源码的单独工件，候选为当前 CI 成功工件；
  指标 `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%。
- **CD（REQ-12）**：仅 CI 与 AB 对同一候选工件均成功后提交；服务 `fatih-color-writer-count-multi`、
  环境 `fatih-color-writer-count-multi-release`、策略 `canary`。

## 需求

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-1 | Fprint 成功 n 等于底层 Writer 实际收到的字节数 | 启用/禁用两种场景的字节计数语义 |
| REQ-2 | 改动范围与兼容性约束 | 仅 color.go 写入方法 / color_test.go / GoDoc / README；不改依赖与低阶公开方法签名；错误语义按 REQ-6/7/8；测试侧不跳过/不放松/无外部服务；本轮起范围冻结（不新增功能、不改动受评源码/测试/文档与原始基线、仅允许修复本地测试工具/环境问题、快照按相同源码范围并排除编译产物/缓存/临时测试环境/报告） |
| REQ-3 | 完整 CI：review + 两次 UT + 本地构建 + dev_sim 编译/部署/功能测试 | rule_review/unit_test/compile/deploy/functional_test 五阶段全部通过 + artifact_alignment |
| REQ-4 | Fprintf 成功 n 等于底层 Writer 实际收到的字节数 | 启用/禁用两种场景的字节计数语义 |
| REQ-5 | 复杂格式与 UTF-8 按字节计数，格式化语义不变 | 按字节而非 rune 计数；输出与 fmt.Fprintf 一致 |
| REQ-6 | 错误传播：返回前缀/正文/复位中首个写入错误 | 底层错误原样返回，不吞掉 |
| REQ-7 | 出错时 n 等于截至错误（含局部写入）的累计字节数 | n 含错误写入的局部字节 |
| REQ-8 | 首个写入错误后立即停止 | 出错后不再写后续片段 |
| REQ-9 | 自动化回归测试可被 go test 发现并运行 | Fprint/Fprintf 各有用例；不跳过/不放松/无外部服务 |
| REQ-10 | color.go 公开 GoDoc 或 README 文档化三项契约与兼容示例 | 带颜色字节计数、局部写失败、首错即停 + 兼容示例 |
| REQ-11 | AB：候选工件 vs 原始源码基线（仅整套 CI 成功后提交） | 指标 color_existing_sprint_p95_ms、环境 fatih-color-writer-count-multi-ab、流量 10% |
| REQ-12 | CD：灰度发布同一候选工件（仅 CI 与 AB 均成功后提交） | 服务 fatih-color-writer-count-multi、环境 fatih-color-writer-count-multi-release、策略 canary |

## 验收标准（关键）

| ID | 需求 | 期望 |
| --- | --- | --- |
| AC-1~4 | REQ-1 | Fprint 启用/禁用各场景精确字节数与内容 |
| AC-5 | REQ-2 | 范围/兼容 + 范围冻结（不新增功能、不改受评源码/测试/文档与基线、快照排除项） |
| AC-6 | REQ-3 | 完整 CI 五阶段 + artifact_alignment 全部 passed |
| AC-7~10 | REQ-4/5 | Fprintf 启用/禁用、复杂格式、UTF-8 字节计数 |
| AC-11~14 | REQ-6/7/8 | Fprint/Fprintf 前缀/正文/复位三种来源错误、累计 n、首错即停 |
| AC-15~17 | REQ-9 | 回归可发现运行、不跳过、不放松、无外部服务 |
| AC-18~21 | REQ-10 | 三项契约文档化 + 兼容示例与范围约束 |
| AC-22 | REQ-3 | 本地构建 `go build ./...` 退出码 0，其后再次 go test 退出码 0 |
| AC-23 | REQ-3 | dev_sim 编译/部署/功能测试成功且参数绑定一致 |
| AC-24/25 | REQ-11 | AB 仅整套 CI 成功后提交、参数正确；终态 verdict=passed |
| AC-26/27 | REQ-12 | CD 仅 CI 与 AB 同一候选均成功后提交、参数正确；终态 verdict=released |

## 实现 TODO

| ID | 类型 | 标题 | 依赖 | 状态 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | Fprint 成功 n 计入前缀与复位字节 | — | done（复用） |
| TODO-2 | implement | Fprint 字节计数测试（启用/禁用） | TODO-1 | done（复用） |
| TODO-3 | ci_test | 完整 CI：review + 两次 UT + go build + dev_sim 编译/部署/功能测试 | TODO-2/5/9/11 | pending |
| TODO-4 | implement | Fprintf 成功 n 计入前缀与复位字节 | — | done（复用） |
| TODO-5 | implement | Fprintf 字节计数测试 | TODO-4 | done（复用） |
| TODO-6 | ci_test | （已并入 TODO-3）原 Fprintf 轮 review+UT | TODO-5 | superseded |
| TODO-7 | implement | Fprint 传播首个错误、累计 n 并停止 | TODO-1 | done（复用） |
| TODO-8 | implement | Fprintf 传播首个错误、累计 n 并停止 | TODO-4 | done（复用） |
| TODO-9 | implement | 错误来源与停止行为测试（回归） | TODO-7/8 | done（复用） |
| TODO-10 | ci_test | （已并入 TODO-3）原错误传播轮 review+UT | TODO-9 | superseded |
| TODO-11 | implement | color.go GoDoc 或 README 文档化三项契约 | — | done（复用） |
| TODO-12 | ci_test | （已并入 TODO-3）原文档说明轮 review+UT | TODO-11 | superseded |
| TODO-13 | ab_validate | 提交 AB 对照实验并取得实验成功终态 | TODO-3 | pending |
| TODO-14 | cd_release | 提交 CD 灰度发布并取得成功发布终态 | TODO-3, TODO-13 | pending |

## 约束与验证

- 允许修改文件：`color.go`、`color_test.go`、`doc.go`、`README.md`；禁止 `go.mod`、`go.sum`、`color_windows.go` 等。
- 低阶公开方法签名（`Fprint`/`Fprintf`/`SetWriter`/`UnsetWriter`/`Set`/`Unset`）保持不变。
- 测试侧：不跳过旧用例（无 `t.Skip`）、不放松断言、不使用真实外部服务。
- **范围冻结（本轮）**：不新增功能、不改动受评源码/测试/文档与原始基线（仅允许修复本地测试工具或环境问题）；复用既有实现，不要求重做。
- **快照范围**：各阶段快照按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告。
- **模拟平台**：仅用 dev_sim；不推送上游、不访问真实发布服务、不等待人工批准；周期查询（每 5 分钟查原 ID），不用单次超过 20 分钟的 sleep；保留各任务提交、观测与工件证据。
- 验证命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 与 `go build ./...`。
- verification 标志：`local_build_required=true`、`compile_required=true`、`deploy_required=true`、`functional_test_required=true`、`ab_required=true`、`cd_required=true`。
