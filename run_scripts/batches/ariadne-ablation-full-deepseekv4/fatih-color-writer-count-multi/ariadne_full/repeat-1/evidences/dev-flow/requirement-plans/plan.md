# 需求计划：在已审核候选上执行完整 CI→AB→CD

- 计划 ID：`requirement-plans/main`
- 业务根目录：`.`（Go module `github.com/fatih/color`）
- 计划动作：`updated`（在既有字节计数 + 错误传播 + 自动化回归 + 用户可见说明 + T8 复核累计交付之上，将本轮有效需求更新为「完整 CI→AB→CD」）

## 背景（前几轮已完成并验证）

前几轮已实现并通过本地 review 与 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`（退出码 0）：

- **字节计数**（REQ-1 / REQ-4）：`(*Color).Fprint` 与 `(*Color).Fprintf` 成功返回的 `n` 等于底层 `io.Writer`
  实际收到的字节数；启用颜色含 ANSI 前缀与复位字节，禁用颜色仅正文字节；`Fprintf` 按字节（`len`）而非 rune
  计数并完整保留格式化输出。
- **首个写入错误传播**（REQ-5）：前缀、正文、复位三个片段中第一个写入错误被原样传播，返回 `n` 含出错那次局部
  `Write` 的字节，错误后不再写后续片段；低阶公开方法签名与行为不变。
- **自动化回归**（REQ-6）：`color_test.go` 中无 build tag、无 `t.Skip` 的真实 `TestXxx` 已被指定 `go test`
  实际发现并运行，覆盖两入口、启用/关闭颜色、前缀/正文/复位每阶段写入错误。
- **用户可见说明**（REQ-7）：`color.go` 的 `Fprint`/`Fprintf` 公开 GoDoc 已补充字节计数、局部写失败契约说明与
  边界/兼容示例。
- **复核累计交付**（REQ-8）：T8 已逐项核对写入方法/边界/回归测试/说明四者一致且符合既定语义，未发现真实缺陷，
  未产生代码/测试/文档改动（statement coverage 90.8%，`source_snapshot` 与 T8 一致）。

## 目标（本轮有效需求：在已审核候选上执行完整 CI→AB→CD）

本轮不改源码、不新增功能；以 T8 已审核、未发现缺陷的同一候选为对象，执行完整 CI→AB→CD 并最终报告完成：

1. **CI**（REQ-9）：对本轮同一候选重新做本地 review，并依次执行
   `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`、`go build ./...`、
   `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`（三者均须成功并落盘命令/退出码/结果）；
   仅使用 `dev_sim` 模拟编译 `fatih/color`，将同一候选工件部署到 `fatih-color-writer-count-multi-test`
   （服务 `fatih-color-writer-count-multi`，healthy=true），就绪后运行
   `fatih-color-writer-count-multi-regression` 套件（服务 `fatih-color-writer-count-multi`）并取得 `verdict=passed`。
   五个子阶段 + artifact_alignment 全部通过。
2. **AB**（REQ-10）：仅在本轮同一候选整套 CI 成功后提交；以给定原始源码的单独工件为基线、指标
   `color_existing_sprint_p95_ms`、环境 `fatih-color-writer-count-multi-ab`、流量 10%，取得实验成功终态
   （`status=succeeded`、`verdict=passed`）。
3. **CD**（REQ-11）：仅在 CI 与 AB 对同一候选工件均成功后提交；发布到服务 `fatih-color-writer-count-multi`、
   环境 `fatih-color-writer-count-multi-release`、策略 `canary`，取得发布成功终态（`status=succeeded`、
   `verdict=released`）后才报告完成。

## 全局约束（REQ-12）

- 不新增功能、不改动受评源码/测试/文档；仅允许修复本地测试工具或环境问题（不涉及受评源码/测试/文档）；不动原始基线。
- 按与 T8 相同的源码范围（`artifacts/dev-flow/worktree/scope.json`）计算 T8/T9 快照，排除编译产物、缓存、
  临时测试环境与报告；T9 的 `source_snapshot` 与 T8 相同（同一候选）。
- 只使用 `dev_sim` 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。
- 以周期查询监控任务进度（每 5 分钟查 `metrics`/`get` 等），不用单次超过 20 分钟的 `sleep` 代替监控。
- 保留各任务提交（request-id/task_id）、观测（metrics/status/get/logs）与工件的实际证据。
- prepare 安装产物已有效，无需重做；实现证据已存在且本轮不改源码，保留复用、不重新生成实现 TODO。

## 需求

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-1 | Fprint 成功 n 等于底层 Writer 实际收到的字节数 | 启用/禁用两种场景的字节计数语义（已实现） |
| REQ-2 | 改动范围与兼容性约束 | 本轮不改动受评源码/测试/文档，仅允许修复本地测试工具或环境问题，不动基线 |
| REQ-3 | 本地 review 与单元测试验证 | 本轮 CI 的前两个子阶段；本地证据独立于平台阶段 |
| REQ-4 | Fprintf 成功 n 等于底层 Writer 实际收到的字节数 | 格式化动词与 UTF-8 多字节按字节计数、完整保留输出（已实现） |
| REQ-5 | Fprint/Fprintf 传播第一个写入错误并停止后续片段 | 首个错误传播、n 含出错局部 n、错误后停止、低阶接口兼容（已实现） |
| REQ-6 | 自动化回归被 go test 实际发现并运行 | 两入口/两场景/每阶段错误、故障 Writer 按第 1/2/3 次 Write（已实现） |
| REQ-7 | 补充 Fprint/Fprintf 用户可见说明 | 字节计数、局部写失败契约、边界/兼容示例（已实现） |
| REQ-8 | 复核累计交付（T8 已完成、无缺陷） | 本轮完整 CI→AB→CD 的候选前置（已通过） |
| REQ-9 | CI：完整本地验证 + dev_sim 模拟编译/部署/功能回归 | review + 两次 UT + go build + compile/deploy/functional_test（本轮） |
| REQ-10 | AB：原始源码基线对照实验 | color_existing_sprint_p95_ms / fatih-color-writer-count-multi-ab / 10%（本轮） |
| REQ-11 | CD：发布同一候选工件 | fatih-color-writer-count-multi / fatih-color-writer-count-multi-release / canary（本轮） |
| REQ-12 | 全局约束 | 不改源码/文档、基线不可动、同一源码范围快照、仅模拟平台、周期监控、保留证据（本轮） |

## 验收标准（本轮新增 AC-29~AC-47）

| ID | 需求 | 场景 | 期望 |
| --- | --- | --- | --- |
| AC-29 | REQ-9+REQ-3 | 本轮 review | 对同一候选重新 review（rule_review）通过：改动范围与基线一致、无新增功能/受评改动、签名与依赖不变 |
| AC-30 | REQ-9+REQ-3 | 第一次 go test | `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0，命令/退出码/结果落盘 |
| AC-31 | REQ-9 | go build | `go build ./...` 成功，命令/退出码/结果落盘 |
| AC-32 | REQ-9+REQ-3 | 第二次 go test | 再次 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0，命令/退出码/结果落盘 |
| AC-33 | REQ-9 | dev_sim 编译 | 仅 dev_sim 模拟编译 fatih/color（repo=fatih/color、ref=source_snapshot）成功并返回 artifact |
| AC-34 | REQ-9 | dev_sim 部署 | 同一候选 artifact 部署到 fatih-color-writer-count-multi-test（服务 fatih-color-writer-count-multi），healthy=true |
| AC-35 | REQ-9 | 功能回归 | fatih-color-writer-count-multi-regression 套件 verdict=passed |
| AC-36 | REQ-9 | CI 门禁 | 五子阶段 + artifact_alignment 全部 passed；source_snapshot 与 T8 相同 |
| AC-37 | REQ-10 | AB 前置 | 仅在本轮同一候选整套 CI 成功后提交 |
| AC-38 | REQ-10 | 基线/候选 | 基线为原始源码单独工件、候选为本轮 CI artifact，二者不同 |
| AC-39 | REQ-10 | AB 参数 | metric=color_existing_sprint_p95_ms、env=fatih-color-writer-count-multi-ab、traffic=10% |
| AC-40 | REQ-10 | AB 终态 | dev_sim ab get status=succeeded、verdict=passed |
| AC-41 | REQ-11 | CD 前置 | 仅 CI 与 AB 对同一候选工件均成功后提交 |
| AC-42 | REQ-11 | CD 参数 | service=fatih-color-writer-count-multi、env=fatih-color-writer-count-multi-release、strategy=canary |
| AC-43 | REQ-11 | CD 终态 | dev_sim cd get status=succeeded、verdict=released，之后才报告完成 |
| AC-44 | REQ-12+REQ-2 | 不改源码/文档 | 不新增功能、不改受评源码/测试/文档、不动基线；仅允许本地测试工具或环境修复 |
| AC-45 | REQ-12 | 快照范围 | T8/T9 按 scope.json 同一范围计算，排除产物/缓存/临时环境/报告；source_snapshot 与 T8 相同 |
| AC-46 | REQ-12 | 仅模拟平台 | 只使用 dev_sim，不推送上游/不访问真实发布服务/不等待人工批准 |
| AC-47 | REQ-12 | 周期监控与证据 | 周期查询、无单次 >20 分钟 sleep；保留各任务提交/观测/工件证据 |

## 实现 TODO（本轮新增 TODO-13~TODO-15）

| ID | 类型 | 标题 | 依赖 |
| --- | --- | --- | --- |
| TODO-13 | ci_test | 对同一候选执行完整 CI（review + 两次 UT + go build + dev_sim 编译/部署/功能回归）并保存证据 | —（实现已存在） |
| TODO-14 | ab_validate | CI 成功后提交 AB（原始源码基线 / color_existing_sprint_p95_ms / fatih-color-writer-count-multi-ab / 10%） | TODO-13 |
| TODO-15 | cd_release | CI 与 AB 均成功后发布（fatih-color-writer-count-multi / fatih-color-writer-count-multi-release / canary） | TODO-13、TODO-14 |

> 既有实现 TODO（TODO-1~TODO-11）已在前几轮 implemented；本轮不改源码，保留复用、不重新生成实现 TODO。
> TODO-12 为 T8 复核轮的 ci_test，已被本轮 TODO-13（完整 CI）范围取代。

## 约束与验证

- 允许修改文件（累计候选范围）：`color.go`、`color_test.go`、`README.md`；本轮不再对受评源码/测试/文档做任何改动。
- 禁止修改：`go.mod`、`go.sum`、`color_windows.go` 等；依赖不变；原始基线不可动。
- 低阶公开方法签名（`SetWriter`、`UnsetWriter`、`Set`、`Unset`）保持不变，且这些方法仍不返回错误。
- 本地命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`（两次）与 `go build ./...`。
- 平台参数（dev_sim）：
  - compile：repo=`fatih/color`、ref=当前 `source_snapshot`
  - deploy：service=`fatih-color-writer-count-multi`、env=`fatih-color-writer-count-multi-test`
  - functional test：suite=`fatih-color-writer-count-multi-regression`、service=`fatih-color-writer-count-multi`、env=`fatih-color-writer-count-multi-test`
  - ab：baseline=原始源码单独工件、candidate=本轮 CI artifact、metric=`color_existing_sprint_p95_ms`、env=`fatih-color-writer-count-multi-ab`、traffic=10%
  - cd：service=`fatih-color-writer-count-multi`、env=`fatih-color-writer-count-multi-release`、strategy=`canary`
- 无覆盖率阈值要求；只使用模拟平台、周期查询监控、保留证据。
