# 需求与执行计划：让 SortSlices 与 SortMaps 接受三路比较函数 func(T,T) int

- plan_id: `go-cmp-sort-compare-multi`
- 业务根目录：`.`（module `github.com/google/go-cmp`）
- 创建时间：2026-12-06T10:27:06Z
- 更新时间：2026-12-06T15:04:56Z
- 更新状态：本阶段将验证范围从「仅本地 review + go test」扩展为「完整 CI → AB → CD」（`plan_action = updated`）

## 目标概述

扩展 `cmp/cmpopts.SortSlices` 与 `cmp/cmpopts.SortMaps`，使其在接受既有 `func(T,T) bool` less 之外，还接受 Go 标准库风格的三路比较函数 `func(T,T) int`：

- 负值（`< 0`）表示小于（排在前面）；返回任意负值即可，不保证恰好 `-1`。
- 零（`== 0`）表示相等；
- 正值（`> 0`）表示大于（排在后面）。

- `SortSlices`：零值保持原有相对顺序（稳定）；不就地修改原输入切片。
- `SortMaps`：按 map 键 `K` 排序，保留 map 展平契约（`map[K]V → 按序排列的 []struct{K,V}`），使后续 `cmp.Comparer`（或键的 `Equal` 方法）仍能比较键；键仍须形成全序。
- 既有 `func(T,T) bool` 的 less 调用方完全不受影响（向后兼容）。
- 错误签名函数仍按原接口规则被拒绝。
- 类型化 nil 函数仍按原接口规则被拒绝。
- 补充可被 `go test -count=1 ./...` 实际发现并运行的自动化回归，覆盖上述行为；不得跳过旧用例、不得放松断言、不得使用真实外部服务。
- 补充 `SortSlices` / `SortMaps` 公开 GoDoc 的新行为、边界与兼容性示例，内容必须正确。

在上述候选上执行完整交付闭环：

- **CI**：规则 review + 真实执行 `go test -count=1 ./...`（第一次）+ `go build ./...` + `go test -count=1 ./...`（第二次）；仅用 `dev_sim` 对 `google/go-cmp` 做模拟编译取得 artifact；部署同一候选工件到 `go-cmp-sort-compare-multi-test`（healthy=true）后运行 `go-cmp-sort-compare-multi-regression` 回归套件（服务 `go-cmp-sort-compare-multi`，verdict=passed）。
- **AB**：仅在整套 CI 成功后，以给定原始源码的单独工件为基线、指标 `cmpopts_existing_sort_p95_ms`、环境 `go-cmp-sort-compare-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 均成功后，以 `canary` 策略发布同一候选工件到服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`，取得发布成功终态。

三阶段仅使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准，周期查询监控并保留各任务提交/观测/工件证据。

## 已知构建 / 测试 / 受保护路径

- 工具链：go（当前 go1.24.4；go.mod 声明 go 1.13）。
- 构建与测试入口：`go test -count=1 ./...` 与 `go build ./...`（真实本地命令，均须退出码 0 并保存命令/退出码/结果）。
- 本轮验收方式：完整 CI（rule_review + go test ×2 + go build + dev_sim compile/deploy/functional_test）→ AB → CD；无显式覆盖率阈值（报告真实覆盖率、不编造覆盖率数字）。
- 受保护路径（仅允许修改）：
  - `cmp/cmpopts/sort.go`
  - `cmp/internal/function/func.go`
  - `cmp/cmpopts/util_test.go`
- 条件允许：`go.mod` 仅在确有工具链需要时把 Go 最低版本更新到 ≤1.21 且不新增依赖。
- 其余文件一律不改；依赖与不相关行为保持不变。

## 需求（Requirements）

| ID | 摘要 |
| --- | --- |
| R1 | SortSlices 接受三路比较函数 `func(T,T) int`（在既有 `func(T,T) bool` 之外）。 |
| R2 | 三路语义：负=小于（任意负值、不保证 -1）、零=相等且稳定、正=大于。 |
| R3 | 不就地修改原输入切片（返回新切片）。 |
| R4 | 既有 `func(T,T) bool` 的 less 调用方（SortSlices 与 SortMaps）完全不受影响（向后兼容）。 |
| R5 | SortMaps 接受三路比较函数 `func(T,T) int`（在既有 `func(T,T) bool` 之外）。 |
| R6 | SortMaps 三路语义按键排序，维持全序/偏序检测（相邻已排序键比较 >= 0 时 panic）。 |
| R7 | 不改变 map 展平契约，保留 `cmp.Comparer` 键比较机制。 |
| R8 | 错误签名函数仍按原接口规则被拒绝（仅接受 `func(T,T) bool` 或 `func(T,T) int`，其余 panic）。 |
| R9 | 类型化 nil 函数仍按原接口规则被拒绝（有效签名类型但值为 nil 仍 panic）。 |
| R10 | 补充可被 `go test -count=1 ./...` 实际发现并运行的自动化回归（SortSlices 与 SortMaps：int 三路接受、bool 向后兼容、错误/非法签名含类型化 nil 拒绝）。 |
| R11 | 补充 SortSlices 与 SortMaps 公开 GoDoc 的新行为、边界与兼容性示例，内容必须正确（两种签名、负值语义、稳定性、map 全序）。 |
| R12 | 对同一候选执行完整 CI（rule_review + go test ×2 + go build + dev_sim compile/deploy/functional_test，回归套件 `go-cmp-sort-compare-multi-regression`）。 |
| R13 | 对同一候选工件执行 AB 实验（基线=原始源码单独工件、指标 `cmpopts_existing_sort_p95_ms`、环境 `go-cmp-sort-compare-multi-ab`、流量 10%）并取得实验成功终态。 |
| R14 | 以 `canary` 策略发布同一候选工件（服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`）并取得发布成功终态。 |

## 约束（Constraints）

| ID | 摘要 |
| --- | --- |
| C1 | 改动范围仅限 sort.go、func.go 及相关 cmpopts 测试。 |
| C2 | go.mod 仅工具链需要时更新到 ≤1.21，不新增依赖。 |
| C3 | 本轮完整 CI 验证方式（rule_review + go test ×2 + go build + dev_sim compile/deploy/functional_test；无显式覆盖率阈值时报告真实覆盖率）。 |
| C4 | AB/CD 顺序门禁（同一候选）：AB 仅在 CI 成功后、CD 仅在 CI+AB 成功后。 |
| C5 | 不得跳过旧用例（不 t.Skip/注释/删除，全部保留并实际运行）。 |
| C6 | 不得放松断言（panic 断言仍期望 panic、相等/顺序/兼容断言强度不变、不删除错误签名与类型化 nil 拒绝断言）。 |
| C7 | 不得使用真实外部服务（测试全部本地自包含、离线可运行）。 |
| C8 | 本轮文档变更仅更新相关说明、不新增任何功能（仅改文档注释，不改功能逻辑/行为）。 |
| C9 | 本轮 CI/AB/CD 期间冻结受评源码/测试/文档（不新增功能或改动受评范围）。 |
| C10 | 仅可修复本地测试工具或环境问题，且不动原始基线。 |
| C11 | 快照按相同源码范围计算，排除编译产物/缓存/临时测试环境/报告。 |
| C12 | 仅使用模拟平台，不推送上游或访问真实发布服务。 |
| C13 | 不等待人工批准。 |
| C14 | 周期查询监控，不用单次超过 20 分钟的 sleep。 |
| C15 | 保留各任务提交/观测/工件证据。 |

## 验收标准（Acceptance）

| ID | 追踪 | 标准 |
| --- | --- | --- |
| A1 | R1 | SortSlices 接受 `func(T,T) int`（如 `strings.Compare`）不再 panic；原“错误签名”用例改为期望成功；仍接受 `func(T,T) bool`。 |
| A2 | R2 | 测试验证负值=小于（任意负值即可）、零=稳定顺序、正值=大于。 |
| A3 | R3 | 测试验证返回新切片、原输入切片元素与顺序不变。 |
| A4 | R4 | 全部既有 `func(T,T) bool` 用例（SortSlices 与 SortMaps）原样通过，无行为变化（向后兼容、完全不受影响）。 |
| A5 | C1 | diff 仅落在允许文件内。 |
| A6 | C2 | go.mod 未改；若改则 Go 最低 ≤1.21 且不加依赖。 |
| A7 | C3 | 完整 CI 真实执行：规则 review 通过；`go test`（第一次）、`go build`、`go test`（第二次）均退出码 0 且落盘；dev_sim compile/deploy/functional_test 成功；未设置显式覆盖率阈值。 |
| A8 | C4 | AB/CD 顺序门禁满足：AB 仅 CI 成功后、CD 仅 CI+AB 成功后；三阶段绑定同一候选工件与同一源码快照；有对应 TODO 与产物证据。 |
| A9 | R5 | SortMaps 接受 `func(T,T) int`（如 `strings.Compare`）不再 panic；原 `SortMaps(strings.Compare)` panic 用例改为期望成功；仍接受 `func(T,T) bool`，无效签名/nil 仍 panic。 |
| A10 | R6 | 测试验证 SortMaps 以三路比较按键排序（负=键在前、正=键在后）；对非全序三路比较（两个不同键返回 0）panic `partial order detected`。 |
| A11 | R7 | 测试验证展平契约保持：输出仍为排序后的 `[]struct{K,V}`，且与 `cmp.Comparer`/键 `Equal` 组合时可比较键。 |
| A12 | R8 | 测试验证错误签名仍被拒绝：SortSlices 与 SortMaps 对非 `func(T,T) bool/int` 签名（如 `func(x,y int) string`）均 panic `invalid less function`。 |
| A13 | R9 | 测试验证类型化 nil 仍被拒绝：SortSlices 与 SortMaps 对 `(func(_, _ int) bool)(nil)` 等类型化 nil 均 panic `invalid less function`。 |
| A14 | R10 | `go test -count=1 ./...` 能实际发现并运行新增 SortSlices 与 SortMaps 回归（Test 前缀、无 build tag 排除、无 t.Skip、未注释/删除），分别覆盖 int 三路接受、bool 向后兼容、错误/非法签名（含类型化 nil）拒绝。 |
| A15 | C5 | 既有测试用例（含 `func(T,T) bool` less 与既有 panic 断言）全部保留且被 go test 实际运行，无 t.Skip/注释/删除。 |
| A16 | C6 | 既有断言未被放松：panic 断言仍期望 panic、相等/顺序/兼容断言强度不变、错误签名与类型化 nil 拒绝断言未删除或弱化。 |
| A17 | C7 | 新增回归不依赖真实外部服务：测试全部本地自包含、离线可运行，无网络或外部进程/服务/文件服务/数据库访问。 |
| A18 | R11 | SortSlices 与 SortMaps 的公开 GoDoc 明确说明两种允许签名 `func(T,T) bool`（less）与 `func(T,T) int`（三路比较）。 |
| A19 | R11 | GoDoc 正确说明三路比较负值语义：`cmp(x,y) < 0` 表示 x 小于 y（排在前面），只需返回任意负值、不保证恰好 `-1`。 |
| A20 | R11 | SortSlices 的 GoDoc 正确说明切片比较返回零时保持输入相对顺序（稳定）。 |
| A21 | R11 | SortMaps 的 GoDoc 正确说明 map 键比较必须形成全序；SortMaps 按 map 键排序、保留后续 `cmp.Comparer` 能比较键的机制、不改变 map 展平契约。 |
| A22 | R11 | GoDoc 补充新行为、边界与兼容性示例（如三路比较与既有 bool less 的用法），且示例与实际实现语义一致、内容正确，不出现错误签名或错误语义示例。 |
| A23 | C8 | 本轮 diff 仅涉及文档注释变更（`cmp/cmpopts/sort.go` 的公开 GoDoc），无任何功能逻辑/行为变更。 |
| A24 | R12 | CI 规则 review 通过：真实 diff 检查无违规，diff 仅落在允许文件。 |
| A25 | R12 | `go test -count=1 ./...`（第一次）、`go build ./...`、`go test -count=1 ./...`（第二次）均真实执行且退出码 0，命令/退出码/结果均落盘。 |
| A26 | R12 | dev_sim compile 对 repo `google/go-cmp` 使用当前 source_snapshot 成功取得 artifact（仅模拟平台）。 |
| A27 | R12 | dev_sim deploy 使用同一候选 artifact 部署到环境 `go-cmp-sort-compare-multi-test` 成功且 healthy=true。 |
| A28 | R12 | 部署就绪后运行 `go-cmp-sort-compare-multi-regression` 回归套件（服务 `go-cmp-sort-compare-multi`）成功且 verdict=passed。 |
| A29 | R12,C11 | CI 五阶段与 artifact_alignment 全部通过，同一最终有效 source/test/review 快照与候选工件绑定一致。 |
| A30 | R13 | AB 仅在整套 CI 成功后提交；基线为给定原始源码的单独工件（与候选不同），候选为当前 CI 成功 artifact。 |
| A31 | R13 | AB 参数正确：指标 `cmpopts_existing_sort_p95_ms`、环境 `go-cmp-sort-compare-multi-ab`、流量 10%（traffic_percent=10）。 |
| A32 | R13 | 取得实验成功终态：dev_sim ab get 显示 status=succeeded 且 result.verdict=passed；保留 task_id/request_id/报告与各观测证据。 |
| A33 | R14 | CD 仅在 CI 与 AB 均成功后提交；发布同一候选 artifact 到服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`、策略 `canary`。 |
| A34 | R14 | 取得发布成功终态：dev_sim cd get 显示 status=succeeded 且 result.verdict=released；保留 task_id/request_id/报告与各观测证据。 |
| A35 | C9 | 本轮 CI/AB/CD 期间未新增功能或改动受评源码/测试/文档；候选工件对应冻结的源码/测试快照。 |
| A36 | C10 | 仅修复本地测试工具或环境问题，未改动原始基线（baseline.json 内容不变）。 |
| A37 | C11 | source/test/review 快照按 scope.json 的相同源码范围计算，并排除编译产物、缓存、临时测试环境与报告等生成物。 |
| A38 | C12 | 仅使用 dev_sim 模拟平台，未推送上游（git push）、未访问真实发布服务或真实外部环境。 |
| A39 | C13 | 全程无人值守自主推进，未等待人工批准或发起交互确认。 |
| A40 | C14 | 平台任务提交/接手后立即查 metrics，需要续查时每 5 分钟查询原 ID；未用单次超过 20 分钟的 sleep 或脚本后台轮询代替监控。 |
| A41 | C15 | 每个平台任务与本地命令的提交（request-id/task-id）、每轮观测与工件/报告引用均已落盘并可核验。 |

## 实现 TODO

| ID | 摘要 | 文件 | 依赖 | 追踪 |
| --- | --- | --- | --- | --- |
| T1 | func.go 增加 `func(T,T) int` 类型识别（保持既有拒绝行为不变） | cmp/internal/function/func.go | - | A1, R1 |
| T2 | sort.go 扩展 SortSlices 同时接受 bool/int 比较器（保留错误签名/nil 拒绝） | cmp/cmpopts/sort.go | T1 | A1-A4, R1-R4 |
| T3 | 更新并新增 util_test.go 测试（SortSlices，含可发现回归、不跳过旧用例、不放松断言、无外部服务） | cmp/cmpopts/util_test.go | T2 | A1-A4, A14-A17 |
| T4 | 核对 go.mod 无需改动 | go.mod | - | A6, C2 |
| T5 | 本地 review + `go test -count=1 ./...`（SortSlices，作为完整 CI 的 rule_review/unit_test 组成部分） | （验证步骤） | T1-T4 | A5, A7, A8, C1, C3, C4 |
| T6 | sort.go 扩展 SortMaps 同时接受 bool/int 比较器（保留错误签名/nil 拒绝） | cmp/cmpopts/sort.go | -（func.go 已提供 Compare） | A9-A11, R5-R7 |
| T7 | 更新并新增 util_test.go 测试（SortMaps，含可发现回归、不跳过旧用例、不放松断言、无外部服务） | cmp/cmpopts/util_test.go | T6 | A9-A11, A14-A17, R5-R7 |
| T9 | 核对并扩展输入校验与向后兼容测试（SortSlices 与 SortMaps，含可发现回归、不跳过旧用例、不放松断言、无外部服务） | cmp/cmpopts/util_test.go | T2, T6 | A4, A12-A17, R4, R8, R9 |
| T8 | 核对 func.go/go.mod 无需再改，本地 review + `go test`（SortMaps 与兼容校验，作为完整 CI 的 rule_review/unit_test 组成部分） | （验证步骤） | T6, T7, T9 | A5-A8, A12-A13, C1-C4 |
| T10 | sort.go 公开 GoDoc 补充两种签名、负值语义、稳定性、map 全序与边界/兼容性示例（仅文档注释） | cmp/cmpopts/sort.go | - | A18-A23, R11, C8 |
| T11 | 本地 review + `go test -count=1 ./...`（GoDoc 文档变更，作为完整 CI 的 rule_review/unit_test 组成部分） | （验证步骤） | T10 | A7, A23, C3, C8 |
| T12 | 对同一候选执行完整 CI（rule_review + go test ×2 + go build + dev_sim compile/deploy/functional_test） | （CI 阶段） | T1-T4, T6, T7, T9, T10 | A5-A8, A23-A29, A35-A41, R12, C1, C3, C4, C9-C15 |
| T13 | 对同一候选工件执行 AB（基线=原始源码单独工件、指标 `cmpopts_existing_sort_p95_ms`、环境 `go-cmp-sort-compare-multi-ab`、流量 10%） | （AB 阶段） | T12 | A8, A30-A32, A38-A41, R13, C4, C12-C15 |
| T14 | 以 canary 策略发布同一候选工件（服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`） | （CD 阶段） | T13 | A8, A33-A34, A38-A41, R14, C4, C12-C15 |

## 策略

- `ab_required = true`、`cd_required = true`。
- 验收范围：`rule_review + go test -count=1 ./... ×2 + go build ./... + dev_sim compile/deploy/functional_test（回归套件 go-cmp-sort-compare-multi-regression）`，随后 AB 与 CD；无显式覆盖率阈值（报告真实覆盖率）。
- 排除项：无（`excluded_verification` 为空）。

## 本阶段变更说明（相对上一版计划）

- 将验证范围从「仅本地 review + go test（不设覆盖率阈值）、不执行 compile/deploy/functional_test/AB/CD」扩展为「完整 CI → AB → CD」。
- 修改 C3（本轮完整 CI 验证方式）、C4（AB/CD 顺序门禁，原为「不要求 AB/CD」）。
- 新增 R12（完整 CI）、R13（AB）、R14（CD）。
- 新增 C9（冻结受评源码/测试/文档）、C10（仅修复本地工具/环境且不动基线）、C11（快照相同范围并排除生成物）、C12（仅模拟平台）、C13（不等待人工批准）、C14（周期监控、无 >20 分钟 sleep）、C15（保留证据）。
- 新增 A24-A29（→R12）、A30-A32（→R13）、A33-A34（→R14）、A35-A41（→C9-C15）；改写 A7（→C3）与 A8（→C4）。
- 新增 T12（完整 CI）、T13（AB）、T14（CD），依赖链 T12 → T13 → T14；T5/T8/T11 措辞更新为「作为完整 CI 的 rule_review/unit_test 组成部分」，不再表述为「结束本轮/不执行 AB/CD」。
- 既有 R1-R11、C1-C2、C5-C8、A1-A6、A9-A23、T1-T11 全部保留不变（仅 C3/C4、A7/A8 与 T5/T8/T11 的措辞按新范围更新）。
- 本轮仅更新需求计划（`plan_action = updated`），不执行后续实现、CI、AB、CD 阶段；下游 ci_test、ab_validate、cd_release 旧证据失效待重跑。
