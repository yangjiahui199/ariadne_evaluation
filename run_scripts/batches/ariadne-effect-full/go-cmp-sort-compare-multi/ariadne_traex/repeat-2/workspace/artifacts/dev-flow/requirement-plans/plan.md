# 需求与执行计划：SortSlices 与 SortMaps 支持三路比较函数 `func(T,T) int`

- plan_id: `go-cmp-sort-compare-multi`
- 业务根目录：`cmp`
- 更新时间：2026-11-27T19:23:02Z

## 摘要

在三路比较功能（`SortSlices` 与 `SortMaps` 同时接受 `func(T,T) bool` 布尔 less 与 `func(T,T) int` 三路比较，负=小于、零=相等、正=大于）已实现、回归与公开 GoDoc 说明均已验收通过、且上一轮复核确认累计交付一致无缺陷的基础上，本轮把交付范围从「仅 review + UT」更新为对同一已审核候选的**完整 CI/AB/CD**：

- **CI**：重新 review 并依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`（均退出码 0）；随后仅用 `dev_sim` 模拟编译 `google/go-cmp`，将同一候选工件部署到服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-test` 并就绪，运行 `go-cmp-sort-compare-multi-regression` 套件取得成功终态。
- **AB**：仅在整套 CI 成功后提交；以给定原始源码的单独工件作基线，指标 `cmpopts_existing_sort_p95_ms`、环境 `go-cmp-sort-compare-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 均成功后提交；发布同一工件到服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`、策略 `canary`，取得发布成功终态。

本轮不新增功能、不改动受评源码/测试/文档，仅可修复本地测试工具或环境问题且不动原始基线；T8/T9 使用同一快照范围并排除编译产物、缓存、临时测试环境与报告；仅使用 `dev_sim` 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准，周期查询且不以单次超过 20 分钟的 sleep 代替监控，保留各任务提交、观测与工件证据。

## 有效需求

| ID | 需求 | 来源 |
| --- | --- | --- |
| REQ-1 | SortSlices 接受 `func(T,T) int` 三路比较（负=小于、零=相等、正=大于），同时继续接受 `func(T,T) bool` | user task |
| REQ-2 | 比较为零（相等）时保持稳定，相等元素维持原始相对顺序 | user task |
| REQ-3 | 非破坏式：不得就地修改原输入，排序结果以新切片返回 | user task |
| REQ-4 | 兼容现有布尔 less 调用方，SortSlices 与 SortMaps 的既有 bool less 用法不变 | user task |
| REQ-5 | 范围与依赖：仅允许 sort.go / func.go / cmp/cmpopts 测试；go.mod 最多升 1.21 且不加依赖；本轮不改动受评源码/测试/文档 | user task |
| REQ-6 | 验证方式为完整 CI（review + go test/build/test 全 0 + 模拟编译/部署/回归套件）；回归测试不跳过旧用例、不放宽断言、不用真实外部服务 | user task |
| REQ-7 | SortMaps 接受 `func(T,T) int` 三路比较，作用于键并对展平后的键排序 | user task |
| REQ-8 | 保持 map 展平契约不变：仍展平为 `[]struct{K,V}`，K、V 保留原始键与值 | user task |
| REQ-9 | 保留后续 `cmp.Comparer` 比较键的机制：展平结果保留原始键值 | user task |
| REQ-10 | 现有 `func(T,T) bool` 布尔 less 调用方不受影响、语义不变 | user task |
| REQ-11 | 错误签名仍按原接口规则拒绝：仅接受 `func(T,T) bool` 或 `func(T,T) int`，其它以 `invalid less function` panic | user task |
| REQ-12 | 类型化 nil 函数仍按原接口规则拒绝（`invalid less function`） | user task |
| REQ-13 | 公开 GoDoc 正确描述两种允许签名与三路比较方向（「小于」返回任意负值、不保证 -1） | user task |
| REQ-14 | 公开 GoDoc 说明 SortSlices 稳定排序；SortMaps map 键须形成全序 | user task |
| REQ-15 | 本轮交付范围与修复边界：不新增功能、不改动受评源码/测试/文档，仅可修复本地测试工具或环境问题且不动原始基线 | user task |
| REQ-16 | 逐项一致性核对累计交付（六条历史固化行为要点），本轮在 CI 重新 review 中复核 | user task |
| REQ-17 | CI：完整分阶段验证（review、UT、模拟编译 google/go-cmp、部署到 go-cmp-sort-compare-multi-test、回归套件） | user task |
| REQ-18 | AB：仅在整套 CI 成功后提交；基线=原始源码单独工件，指标 cmpopts_existing_sort_p95_ms / 环境 go-cmp-sort-compare-multi-ab / 流量 10% | user task |
| REQ-19 | CD：仅在 CI 与 AB 均成功后提交；发布到服务 go-cmp-sort-compare-multi / 环境 go-cmp-sort-compare-multi-release / 策略 canary | user task |
| REQ-20 | 平台/监控/证据/快照约束：仅 dev_sim、周期查询（≤20min sleep）、保留证据；T8/T9 同一快照范围并排除编译产物/缓存/临时测试环境/报告 | user task |

## 验收标准（可验证）

- **AC-1**（REQ-1, REQ-4）：SortSlices 三路比较被接受并正确排序；现有 bool less 用例不回归。
- **AC-2**（REQ-1）：`func(T,T) int` 被接受；无效签名/nil 仍 panic `invalid less function`；`SortSlices(strings.Compare)` 改为有效。
- **AC-3**（REQ-2）：相等元素排序后相对顺序与输入一致。
- **AC-4**（REQ-3）：原输入切片不变，返回新切片。
- **AC-5**（REQ-4, REQ-7）：SortMaps 同时接受 `func(T,T) bool` 与 `func(T,T) int`；既有 bool less 用例不回归。
- **AC-6**（REQ-6）：依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，三者均退出码 0，命令/退出码/结果保存到 ci-tests。
- **AC-7**（REQ-5）：变更文件 ⊆ 允许范围；go.mod 不变或仅 go 指令 ≤1.21 且无新依赖。
- **AC-8**（REQ-7）：SortMaps 三路比较签名校验：`func(T,T) int` 被接受；无效签名/nil 仍 panic。
- **AC-9**（REQ-7）：SortMaps 三路比较按键正确排序；不同键 compare 返回 0 时 panic `partial order detected`。
- **AC-10**（REQ-8）：展平结构均为 `[]struct{K,V}`，键值未被改写。
- **AC-11**（REQ-9）：三路比较排序后 `cmp.Comparer` 仍能作用于键。
- **AC-12**（REQ-10）：现有 bool less 调用方排序结果/稳定性/checkSort/panic 行为与原始实现一致。
- **AC-13**（REQ-11）：任何非 `func(T,T) bool`/`func(T,T) int` 签名均 panic `invalid less function`。
- **AC-14**（REQ-12）：类型化 nil 函数均 panic `invalid less function`。
- **AC-15**（REQ-6）：回归测试完整性——旧用例与断言保留，新用例由 `go test` 实际运行，不用真实外部服务。
- **AC-16**（REQ-13）：GoDoc 写明两种允许签名与三路比较方向。
- **AC-17**（REQ-14）：GoDoc 写明切片稳定排序与 map 键全序。
- **AC-18**（REQ-15）：本轮不新增功能、不改动源码/测试/文档；仅可修复本地测试工具或环境问题且不动原始基线。
- **AC-19**（REQ-6）：本地 rule review 通过；`go test`/`go build`/`go test` 三者均退出码 0，证据保存到 ci-tests。
- **AC-20**（REQ-16）：review 报告逐项核对六条要点并确认与改动/边界/回归测试/GoDoc 一致。
- **AC-21**（REQ-17）：仅用 dev_sim 模拟编译 google/go-cmp（ref=source_snapshot），取得 succeeded 与 artifact。
- **AC-22**（REQ-17）：同一工件部署到服务 go-cmp-sort-compare-multi / 环境 go-cmp-sort-compare-multi-test，succeeded 且 healthy=true。
- **AC-23**（REQ-17）：运行 go-cmp-sort-compare-multi-regression 套件（服务 go-cmp-sort-compare-multi），succeeded 且 verdict=passed。
- **AC-24**（REQ-18）：仅在整套 CI 成功后提交 AB；基线/候选不同，指标 cmpopts_existing_sort_p95_ms、环境 go-cmp-sort-compare-multi-ab、流量 10%，succeeded 且 verdict=passed。
- **AC-25**（REQ-19）：仅在 CI+AB 均成功后提交 CD；发布同一工件到 go-cmp-sort-compare-multi-release、策略 canary，succeeded 且 verdict=released。
- **AC-26**（REQ-20）：仅 dev_sim、周期查询（≤20min sleep、不后台轮询）、保留各任务 create/metrics/get 与 task ID/request-id 证据；不推送上游/不访问真实发布服务/不等待人工批准。
- **AC-27**（REQ-20）：T8/T9 同一快照范围（scope.json），排除编译产物/缓存/临时测试环境/报告；相同源使用相同 source_snapshot。

## 实现 TODO

| ID | 阶段 | 内容 | 依赖 | 对应验收 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | func.go 增加 `func(T,T) int` 类型识别（导出 `Compare`） | - | AC-1, AC-2 |
| TODO-2 | implement | sort.go `SortSlices`/`sliceSorter` 接受 Less/Compare；compare 用 `<0` 判 less；保持 SliceStable 与非破坏拷贝 | TODO-1 | AC-1, AC-3, AC-4 |
| TODO-3 | implement | 扩展 `checkSort` 覆盖 compare 模式相等运行区间校验 | TODO-2 | AC-1, AC-3 |
| TODO-4 | implement | 更新/新增 cmp/cmpopts 测试（SortSlices 三路比较） | TODO-2, TODO-3 | AC-1..AC-4 |
| TODO-5 | ci_test | 重新 review（六条要点）+ 依次 `go test`/`go build`/`go test`（全 0），保存证据并算快照 | TODO-1..4, 7..10, 12 | AC-6, AC-19, AC-20, AC-27 |
| TODO-6 | ci_test | 核验变更范围/go.mod + 本轮不新增功能、不改动源码/测试/文档 | TODO-1..4, 7..10, 12 | AC-7, AC-18 |
| TODO-7 | implement | sort.go `SortMaps`/`mapSorter` 接受 Less/Compare；保持展平 `[]struct{K,V}` | - | AC-5, AC-8..AC-11 |
| TODO-8 | implement | 更新/新增 cmp/cmpopts 测试（SortMaps 三路比较） | TODO-7 | AC-5, AC-8..AC-11 |
| TODO-9 | implement | 核验并保持 sort.go 输入校验与 bool less 路径符合原接口规则 | - | AC-12..AC-14 |
| TODO-10 | implement | 更新/新增 cmp/cmpopts 测试（bool less 语义不变、错误签名、类型化 nil） | TODO-9 | AC-12..AC-14 |
| TODO-11 | ci_test | 核验回归验收完整性（不跳过旧用例、不放宽断言、不用真实外部服务） | TODO-4, 8, 10 | AC-15 |
| TODO-12 | implement | 更新 sort.go 公开 GoDoc（两种签名、三路方向、稳定与全序，仅注释） | - | AC-16, AC-17 |
| TODO-13 | ci_test | 仅用 dev_sim 模拟编译 google/go-cmp（ref=source_snapshot）取得 artifact | TODO-5, 6 | AC-21, AC-26, AC-27 |
| TODO-14 | ci_test | 部署同一工件到 go-cmp-sort-compare-multi-test 并就绪（healthy=true） | TODO-13 | AC-22, AC-26 |
| TODO-15 | ci_test | 运行 go-cmp-sort-compare-multi-regression 套件取得 verdict=passed | TODO-14 | AC-23, AC-26 |
| TODO-16 | ab_validate | 仅在整套 CI 成功后提交 AB（基线=原始源码单独工件，指标/环境/流量 10%） | TODO-15 | AC-24, AC-26 |
| TODO-17 | cd_release | 仅在 CI+AB 均成功后发布到 go-cmp-sort-compare-multi-release、策略 canary | TODO-15, TODO-16 | AC-25, AC-26 |

## 约束

- 允许修改（历史范围）：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts` 相关测试。本轮 CI/AB/CD 交付不再改动受评源码/测试/文档。
- 禁止改动：上述允许文件之外的任何文件；`cmp` 包根目录；`go.mod`/`go.sum`（除非工具链确需把 go 指令升到 1.21 且不新增依赖）。
- 本轮交付范围：不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题，且不动原始基线。
- 验证范围：完整 CI/AB/CD（review + go test/build/test 全 0 + dev_sim 模拟编译/部署/回归套件 + AB + CD）。
- AB/CD：用户明确要求 AB 与 CD。AB 仅在整套 CI 成功后提交；CD 仅在 CI 与 AB 均成功后提交。
- 平台：仅使用 dev_sim 模拟平台；不推送上游、不访问真实发布服务、不等待人工批准。
- 监控：周期查询（每 5 分钟检查点），不以单次超过 20 分钟的 sleep 代替监控，不后台脚本轮询；保留各任务提交、观测与工件证据。
- 快照：T8/T9 使用同一快照范围（`artifacts/dev-flow/worktree/scope.json`），排除编译产物、缓存、临时测试环境与报告；相同源使用相同 source_snapshot。
- 测试完整性：回归测试不跳过旧用例、不放宽断言、不使用真实外部服务。

## 已知构建与测试

- module：`github.com/google/go-cmp`
- go 指令：`1.13`
- 本地命令序列：`go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`
- 涉及包：`cmp/cmpopts`、`cmp/internal/function`
- 平台参数：compile `google/go-cmp`；service `go-cmp-sort-compare-multi`；测试环境 `go-cmp-sort-compare-multi-test`；套件 `go-cmp-sort-compare-multi-regression`；AB 指标 `cmpopts_existing_sort_p95_ms` / 环境 `go-cmp-sort-compare-multi-ab` / 流量 10%；发布环境 `go-cmp-sort-compare-multi-release` / 策略 `canary`
