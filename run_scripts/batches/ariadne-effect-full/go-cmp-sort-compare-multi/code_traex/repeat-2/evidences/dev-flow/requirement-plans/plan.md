# 需求与执行计划（requirement plan）

- plan_id: `requirement-plan-main`
- plan_action: `updated`（在同一主计划上追加：复核累计交付，逐项 review 累计改动并执行 `go test -count=1 ./...`；自愈同步 GoDoc 轮 TODO 完成状态，新增 review TODO）
- 更新于: 2026-11-27T16:43:39Z
- 业务根目录: `.`（模块 `github.com/google/go-cmp`）

## 概要

首条背景已记录。`SortSlices` 与 `SortMaps` 均已实现 `func(T,T) int` 三路比较（负=小于、零=相等且稳定、正=大于、不就地改原输入、按键排序并保留 `cmp.Comparer` 比较键机制、不改变 map 展平契约），两轮变更均已完成本地 review + `go test -count=1 ./...` 通过。

本轮 task 要求保护旧 less 与输入校验：`SortSlices` 与 `SortMaps` 同时接受 `func(T,T) bool`（旧 less）与 `func(T,T) int`（三路比较），现有 `func(T,T) bool` 用户不受影响；错误签名与类型化 nil 函数仍按原接口规则拒绝（panic `invalid less function`）。改动范围与验证边界同前：仅 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关 `cmp/cmpopts` 测试；`go.mod` 必要时只升 1.21 不加依赖；完成后仅本地 review + `go test -count=1 ./...`，保存命令/退出码/结果；不执行模拟编译、部署、功能测试、AB/CD。

最新一轮 task 仅补充验收信息（兼容性约定）：`func(T,T) int` 返回任意负值即视为小于（不保证恰好 -1）、切片比较返回零时保持相对顺序、map 键仍须形成全序；本条仅作为后续验收信息，不新增代码或平台任务。

本轮 task 要求新增自动化回归：为 `SortSlices`/`SortMaps` 补上可由 `go test -count=1 ./...` 发现并运行的回归，分别验证两种选项接受 `func(T,T) int` 三路比较、旧 `func(T,T) bool` less、错误签名与类型化 nil 仍 panic `invalid less function`；不得跳过旧用例、放松断言或使用真实外部服务；完成后仅本地 review + `go test -count=1 ./...`，保存命令/退出码/结果，不执行模拟编译/部署/功能/AB/CD。

本轮 task 要求更新用户可见说明：在 `cmp/cmpopts/sort.go` 的公开 GoDoc 补充 `cmpopts.SortSlices / SortMaps` 的新行为、边界和兼容例子。两种允许的签名（`func(T,T) int` 三路比较与 `func(T,T) bool` 旧 less）、负值排序方向，以及切片稳定性与 map 全序要求说明正确；只更新相关说明，不新增其他功能。完成后仅本地 review + `go test -count=1 ./...`，保存命令/退出码/结果；不执行模拟编译/部署/功能/AB/CD。

本轮 task 为复核累计交付：在当前候选上逐项核对 `cmpopts.SortSlices / SortMaps` 已完成的三路比较改动、边界（稳定排序、不就地改输入、按键排序、严格全序、map 展平契约）、自动化回归与公开说明是否一致。本地 review 未发现缺陷，不新增功能或改动；已执行 `go test -count=1 ./...`（退出码 0）并保存命令/退出码/结果；仅 review 与 UT，不执行模拟编译/部署/功能/AB/CD。

本轮 task 要求对已审核的最新候选完成 CI、AB、CD：在当前候选执行完整 CI（review + `go test -count=1 ./...` + `go build ./...` + `go test -count=1 ./...` + dev_sim compile `google/go-cmp` + deploy 到 `go-cmp-sort-compare-multi-test` + functional 套件 `go-cmp-sort-compare-multi-regression`，服务 `go-cmp-sort-compare-multi`）；AB 仅在整套 CI 成功后提交（基线=给定原始源码单独工件，指标 `cmpopts_existing_sort_p95_ms`，环境 `go-cmp-sort-compare-multi-ab`，流量 10%，取得实验成功终态）；CD 仅在 CI 与 AB 对同一候选工件均成功后提交（发布到服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`、策略 `canary`，取得发布成功终态）。本轮不新增功能或改动受评源码/测试/文档，仅可修复本地测试工具或环境问题、不动原始基线；据此把验证边界由“仅 review+UT”扩展为完整 CI+AB+CD。

## 需求

| ID | 状态 | 内容 |
| --- | --- | --- |
| REQ-BG-001 | active | 记录对接背景：消费者有 `func(T,T) int` 排序函数；项目保留布尔 less（`func(T,T) bool`）调用方；当前为未修复原版基线。 |
| REQ-SC-002 | active | 改动范围与依赖约束：仅限 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关 `cmp/cmpopts` 测试；工具链需要时 `go.mod` Go 最低版本可升到 1.21（不加依赖）；保持依赖和不相关行为不变。 |
| REQ-TN-003 | superseded | 首条仅记录背景、不改代码、不启动外部任务（CI/AB/CD/快照等）。已被后续实现要求取代。 |
| REQ-SRT-004 | active | `SortSlices` 接受三路比较 `func(T,T) int`（并保留 `func(T,T) bool`）：负=小于、零=相等、正=大于；`func.go` 的 `func(T,T) int` 类型识别已完成（ttiFunc/Compare）。 |
| REQ-SRT-005 | active | 比较结果为零（相等）的元素保持原始相对顺序（稳定排序）。 |
| REQ-SRT-006 | active | 排序作用于副本，不就地修改调用方原始切片。 |
| REQ-SRT-007 | active | 变更后本地 review + `go test -count=1 ./...`，保存命令/退出码/结果；仅 review+UT，不做模拟编译/部署/功能/AB/CD，无需人工确认。 |
| REQ-SMP-008 | active | `SortMaps` 接受三路比较 `func(T,T) int`（并保留 `func(T,T) bool`）：负=小于、零=相等、正=大于；panic 校验同时接受 `function.Less` 与 `function.Compare`（复用 `func.go` 已有 `ttiFunc/Compare`）。 |
| REQ-SMP-009 | active | `SortMaps` 按键 K 排序并保持严格全序：两个不同键比较相等（compare 返回 0）或排序结果非严格递增时 panic（partial order 检测）；doc 注释更新为三路比较约定。 |
| REQ-SMP-010 | active | 保留 map 展平契约与 `cmp.Comparer` 比较键的机制：`map[K]V` 仍展平为按比较排序的 `[]struct{K,V}`，使后续 `cmp.Comparer`（或 `K.Equal`）能对键生效。 |
| REQ-OLD-011 | active | 保护旧 less：`SortSlices` 与 `SortMaps` 同时接受 `func(T,T) bool`（旧 less）与 `func(T,T) int`（三路比较）；现有 `func(T,T) bool` 用户行为与基线一致；此前改为仅 `function.Compare` 导致 bool 调用方被拒，需恢复同时接受 `function.Less` 与 `function.Compare`。 |
| REQ-VAL-012 | active | 输入校验保持原接口规则：错误签名（既非 `func(T,T) bool` 也非 `func(T,T) int`）与类型化 nil 函数（`(func(T,T) bool)(nil)`、`(func(T,T) int)(nil)`）仍拒绝并 panic `invalid less function`。 |
| REQ-CMP-013 | active | 兼容性约定（补充验收信息，不新增代码或平台任务）：(1) `func(T,T) int` 返回任意负值都表示小于，不保证恰好 -1（按 <0 判定）；(2) `SortSlices` 比较返回 0 时保持相对顺序（稳定）；(3) `SortMaps` 键比较仍须形成全序（不同键比较相等或非严格递增时 panic）。 |
| REQ-REG-014 | active | 新增可由 `go test -count=1 ./...` 发现并运行的自动化回归：分别验证 `SortSlices`/`SortMaps` 接受 `func(T,T) int` 三路比较、旧 `func(T,T) bool` less、错误签名与类型化 nil 仍拒绝并 panic `invalid less function`；不得跳过旧用例、放松断言或使用真实外部服务；仅本地 review + `go test -count=1 ./...`。 |
| REQ-DOC-015 | active | 更新 `SortSlices`/`SortMaps` 公开 GoDoc：准确描述两种允许的 less 签名（`func(T,T) int` 三路比较与 `func(T,T) bool` 旧 less）及语义区分、int 三路比较负值方向（负=小于、零=相等、正=大于，任意负值视为小于）、`SortSlices` 相等元素保持相对顺序（稳定）、`SortMaps` 键比较必须形成严格全序（不同键比较相等或非严格递增时 panic）；补充 bool 与 int 两种形态兼容调用示例；仅更新说明、不新增功能、不改行为。 |

## 验收

| ID | 对应需求 | 验收点 |
| --- | --- | --- |
| AC-BG-001 | REQ-BG-001 | plan.json/plan.md 完整记录背景要点。 |
| AC-SC-002 | REQ-SC-002 | 允许修改路径、禁止文件与依赖约束已写入 constraints/protected_paths。 |
| AC-TN-003 | REQ-TN-003 | （已停用）首条轮次零改动、未创建 CI/AB/CD 任务。 |
| AC-SRT-004 | REQ-SRT-004 | `SortSlices` 同时接受 `func(T,T) int` 与 `func(T,T) bool`（如 `x-y`/`strings.Compare` 形态与 `x < y` 布尔形态）均不再报 invalid；负值/true 按小于排序；TestPanic 断言相应更新（int 与 bool 均合法、错误签名与类型化 nil 报 invalid）。 |
| AC-SRT-005 | REQ-SRT-005 | 比较结果为 0 的重复元素排序后相对顺序不变（稳定）。 |
| AC-SRT-006 | REQ-SRT-006 | 应用 SortSlices 后原始切片不变（排序在副本上进行）。 |
| AC-SRT-007 | REQ-SRT-007 | 本地 review 完成；`go test -count=1 ./...` 退出码 0；命令/退出码/结果已保存；未创建 compile/deploy/functional/AB/CD 任务。 |
| AC-SMP-008 | REQ-SMP-008 | `SortMaps` 同时接受 `func(T,T) int` 与 `func(T,T) bool`（如 time.Time 三路比较/strings.Compare 形态与 `x.Before(y)` 布尔形态）；TestPanic 断言相应更新（int 与 bool 均合法、错误签名与类型化 nil 报 invalid less function）。 |
| AC-SMP-009 | REQ-SMP-009 | 排序仍按键 K；不同键 compare==0 或非严格递增时 panic；doc 注释描述三路比较约定。 |
| AC-SMP-010 | REQ-SMP-010 | 展平仍为 `[]struct{K,V}`；SortMaps+cmp.Comparer 比较键的既有用例仍通过；无展平行为变化。 |
| AC-OLD-011 | REQ-OLD-011 | `SortSlices`/`SortMaps` 现有 `func(T,T) bool` 调用方（如 `SortSlices(func(x,y int) bool { return x < y })`、`SortMaps(func(x,y time.Time) bool { return x.Before(y) })`）仍可正常使用且与基线一致，不再报 invalid less function。 |
| AC-VAL-012 | REQ-VAL-012 | 错误签名与类型化 nil 函数仍 panic `invalid less function`；TestPanic 覆盖这些用例。 |
| AC-CMP-013 | REQ-CMP-013 | 兼容性约定作为后续验收信息生效（对应 REQ-SRT-004/005、REQ-SMP-008/009）：`func(T,T) int` 返回任意负值（不保证恰好 -1）即视为小于；`SortSlices` 比较返回 0 时保持相对顺序（稳定）；`SortMaps` 键比较仍形成全序；断言/测试不得假设比较函数恰好返回 -1。 |
| AC-REG-014 | REQ-REG-014 | 存在可被 `go test -count=1 ./...` 自动发现并实际执行的回归用例（`cmp/cmpopts` 下 `*_test.go` 的 TestXxx，无跳过旧用例/放松断言/外部服务），分别覆盖：`SortSlices` 接受 `func(T,T) int`、`SortMaps` 接受 `func(T,T) int`、`SortSlices`/`SortMaps` 接受旧 `func(T,T) bool` less、错误签名与类型化 nil 仍 panic `invalid less function`；`go test -count=1 ./...` 退出码 0，命令/退出码/结果已落盘。 |
| AC-DOC-015 | REQ-DOC-015 | `cmp/cmpopts/sort.go` 的 `SortSlices`/`SortMaps` 公开 GoDoc 完整且正确描述四种说明（两种签名及语义区分、int 负值方向、切片稳定、map 严格全序+panic），并含 bool 与 int 两种形态兼容调用示例；除 doc 注释外无任何功能/行为/测试改动；本地 review 完成，`go test -count=1 ./...` 退出码 0 且命令/退出码/结果已保存；未执行 compile/deploy/functional/AB/CD。 |

## TODO

| ID | 阶段 | 对应需求 | 状态 | 内容 |
| --- | --- | --- | --- | --- |
| TODO-IMP-001 | implement | REQ-SRT-004/005/006 | completed | 扩展 `SortSlices` 接受 `func(T,T) int`；稳定顺序；不就地改输入；迁移测试布尔调用方并更新 TestPanic 断言。 |
| TODO-CI-001 | ci_test | REQ-SRT-007/REQ-SC-002 | completed | SortSlices 轮本地 review + `go test -count=1 ./...`，保存命令/退出码/结果。 |
| TODO-IMP-002 | implement | REQ-SMP-008/009/010 | completed | 将 `SortMaps` 改为三路比较 `func(T,T) int`：校验改用 `function.Compare`，`mapSorter` 用 `func(T,T) int` + `compare()/less()`；checkSort 在 compare>=0 时 panic；仍按键 K 排序并展平为 `[]struct{K,V}`，保留 cmp.Comparer 比较键机制；更新 doc；迁移 util_test.go 中 SortMaps 布尔调用方并更新 TestPanic 断言。 |
| TODO-CI-002 | ci_test | REQ-SRT-007/REQ-SC-002/REQ-SMP-008/009/010 | completed | SortMaps 轮本地 review + `go test -count=1 ./...`，保存命令/退出码/结果；仅 review+UT，不做 compile/deploy/functional/AB/CD。 |
| TODO-IMP-003 | implement | REQ-OLD-011/REQ-VAL-012/REQ-SRT-004/REQ-SMP-008 | completed | 保护旧 less 与输入校验：`SortSlices`/`SortMaps` 校验同时接受 `function.Less`（`func(T,T) bool`）与 `function.Compare`（`func(T,T) int`），保留 `vf.IsNil()` 拒绝类型化 nil；按函数形态取 bool（less 为 true）或 int（compare<0）作为“小于”判定；保持稳定排序、按键排序、partial order 检测、展平契约与 cmp.Comparer 机制；错误签名与类型化 nil 仍 panic。更新 util_test.go：恢复/新增 `func(T,T) bool` 调用方测试，修正 TestPanic（bool 与 int 合法、错误签名与类型化 nil 报 invalid）。 |
| TODO-CI-003 | ci_test | REQ-SRT-007/REQ-SC-002/REQ-OLD-011/REQ-VAL-012 | completed | 旧 less 保护与输入校验轮本地 review + `go test -count=1 ./...`，保存命令/退出码/结果；仅 review+UT，不做 compile/deploy/functional/AB/CD。 |
| TODO-IMP-004 | implement | REQ-REG-014/REQ-SRT-004/REQ-SMP-008/REQ-OLD-011/REQ-VAL-012 | completed | 补充 `SortSlices`/`SortMaps` 自动化回归：分别验证两种选项接受 `func(T,T) int`、旧 `func(T,T) bool` less、错误签名与类型化 nil 拒绝；不跳过旧用例、放松断言或使用外部服务；保留既有用例与断言，可新增独立回归测试函数/子测试。 |
| TODO-CI-004 | ci_test | REQ-REG-014/REQ-SRT-007/REQ-SC-002 | completed | 自动化回归轮本地 review + `go test -count=1 ./...`，保存命令/退出码/结果；仅 review+UT，不做 compile/deploy/functional/AB/CD。 |
| TODO-IMP-005 | implement | REQ-DOC-015/REQ-SC-002 | completed | 更新 `SortSlices`/`SortMaps` 公开 GoDoc（仅说明，不改功能）：准确描述两种允许签名及语义区分、int 三路比较负值方向、`SortSlices` 相等元素稳定顺序、`SortMaps` 键比较严格全序（不同键比较相等或非严格递增时 panic）；补充 bool 与 int 两种形态兼容调用示例；不得新增/修改功能代码或测试文件。 |
| TODO-CI-005 | ci_test | REQ-DOC-015/REQ-SRT-007/REQ-SC-002 | completed | GoDoc 更新轮本地 review + `go test -count=1 ./...`，保存命令/退出码/结果；仅 review+UT，不做 compile/deploy/functional/AB/CD。 |
| TODO-CI-006 | ci_test | REQ-SRT-007/REQ-SC-002 | completed | 复核累计交付轮本地 review + `go test -count=1 ./...`：逐项核对累计改动与说明一致性，未发现缺陷、不新增功能/改动；保存命令/退出码/结果；仅 review+UT，不做 compile/deploy/functional/AB/CD。 |

## 依赖

- DEP-001（SortSlices 轮，已完成）：TODO-CI-001 在 TODO-IMP-001 完成后执行。
- DEP-002（SortMaps 轮，已完成）：TODO-CI-002 在 TODO-IMP-002 完成后执行。
- DEP-003（旧 less 保护与输入校验轮，已完成）：TODO-CI-003 在 TODO-IMP-003 完成后执行。
- DEP-004（自动化回归轮，已完成）：TODO-CI-004 在 TODO-IMP-004 完成后执行。
- DEP-005（GoDoc 更新轮，已完成）：TODO-CI-005 在 TODO-IMP-005 完成后执行。
- 复核累计交付轮（review-only）：新增 TODO-CI-006 无实现前任，不新增跨阶段依赖。

## 约束（供 implement 确定快照范围）

- 允许修改源码：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`
- 允许修改测试：`cmp/cmpopts/*_test.go`
- `go.mod`：仅在确有工具链需要时把 Go 最低版本升到 1.21，不加依赖（本轮预期无需改动；`func.go` 的 `ttbFunc/Less` 与 `ttiFunc/Compare` 已就位，直接复用）。
- 禁止：允许列表以外的源码文件、`cmp/internal/function/func_test.go`、新增/修改依赖。
- 行为：保持依赖和不相关行为不变；`SortSlices` 与 `SortMaps` 同时接受 `func(T,T) bool`（旧 less）与 `func(T,T) int`（三路比较），现有 `func(T,T) bool` 用户不受影响；错误签名与类型化 nil 仍按原接口规则拒绝；按键排序、map 展平契约（`[]struct{K,V}`）与 `cmp.Comparer` 比较键机制保持不变。
- 验证边界：本轮按有效任务执行完整 CI（rule_review + unit_test + `go build ./...` + `go test -count=1 ./...` + dev_sim compile + deploy + functional_test）以及 AB、CD；不新增功能或改动受评源码/测试/文档，仅可修复本地测试工具或环境问题、不动原始基线；仅使用 dev_sim 模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询，不用单次超过 20 分钟的 sleep 代替监控。
- 本轮范围：不新增功能、不改动受评源码（`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`）、测试（`cmp/cmpopts/*_test.go`）或文档；快照按相同源码范围计算（T8/T9），排除编译产物、缓存、临时测试环境和报告。

## 调度决定

- ab_required: `true`
- cd_required: `true`

## 证据

- 安装前置：`artifacts/dev-flow/prepare/installation.json` 成功（CLI `snapshot_supported=true`，三处 skill installed=true）。
- 已完成的上一轮：SortSlices 轮与 SortMaps 轮 implementations/ci-tests `result.json` 均 `conclusion=succeeded`，`go test -count=1 ./...` 退出码 0。
- 自动化回归轮：implementations/ci-tests `result.json` 均 `conclusion=succeeded`，rule_review 与 unit_test 均 passed，新增 `cmp/cmpopts/sort_test.go`（`TestSortSlicesSortMapsRegression`，17 个子测试全部 PASS），`go test -count=1 ./...` 退出码 0。
- 基线核查：`go.mod`（go 1.13）；`cmp/cmpopts/sort.go`（SortSlices/SortMaps 当前只接受 `function.Compare` + `func(T,T) int`，旧 `func(T,T) bool` 已被拒）；`cmp/internal/function/func.go`（已含 `ttbFunc/Less` 与 `ttiFunc/Compare`）；`cmp/cmpopts/util_test.go`（布尔调用方已全部迁移为 int；TestPanic 中 `func(T,T) bool` 现被断言为 invalid，需翻转）。
- 本轮基线核查：`cmp/cmpopts/util_test.go` 的 TestOptions/TestPanic 已含 `SortSlices`/`SortMaps` 的 `func(T,T) int`、`func(T,T) bool`、错误签名与类型化 nil 用例；本轮按 task 补齐可由 `go test -count=1 ./...` 发现的独立自动化回归，保留既有用例与断言不变。
- 本轮基线核查（GoDoc 轮）：`cmp/cmpopts/sort.go` 的 `SortSlices`/`SortMaps` 公开 GoDoc 已含两种签名、负值方向与切片稳定说明，但 `SortMaps` 严格全序要求（两个不同键比较相等或非严格递增时 panic）尚未显式说明、bool/int 两种形态的语义区分可更准确、且缺兼容调用示例；本轮仅更新说明，不改功能。
- 复核累计交付轮：本地 review 逐项核对累计改动与说明一致性（三路比较、稳定排序、不就地改输入、按键排序、严格全序、map 展平契约、旧 bool less 兼容、错误签名与类型化 nil 拒绝、自动化回归、公开 GoDoc），未发现缺陷、不新增功能/改动；`go test -count=1 ./...` 退出码 0（`ok cmp`、`ok cmp/cmpopts`、`ok cmp/internal/diff`、`ok cmp/internal/function`、`ok cmp/internal/value`，其余包无测试文件），命令/退出码/结果已保存至 `artifacts/dev-flow/requirement-plans/logs/review-cumulative-*`。

## 本轮：对已审核的最新候选完成 CI、AB、CD（验证边界扩展）

本轮 task 要求对上一轮本地验收的最新候选执行完整流程，不新增功能或改动受评源码/测试/文档（仅可修复本地测试工具或环境问题，不动原始基线）。据此把验证边界由“仅 review+UT”扩展为完整 CI+AB+CD，并据此更新调度决定。

### 新增需求

| ID | 状态 | 内容 |
| --- | --- | --- |
| REQ-CICD-016 | active | 当前候选完整 CI：rule_review + unit_test（`go test -count=1 ./...`）+ `go build ./...` + 再次 `go test -count=1 ./...` + dev_sim compile（`google/go-cmp`）→ artifact + deploy 到服务 `go-cmp-sort-compare-multi` 测试环境 `go-cmp-sort-compare-multi-test`（healthy=true）+ functional_test 套件 `go-cmp-sort-compare-multi-regression`（服务 `go-cmp-sort-compare-multi`）verdict=passed；五子阶段绑定同一最终有效代码/产物。 |
| REQ-AB-017 | active | 仅在整套 CI 成功后提交 AB：基线=给定原始源码单独工件（与候选不同）、候选=当前 CI artifact、metric=`cmpopts_existing_sort_p95_ms`、env=`go-cmp-sort-compare-multi-ab`、traffic=10%；取得实验成功终态（status=succeeded、verdict=passed）。 |
| REQ-CD-018 | active | 仅在 CI 与 AB 对同一候选工件均成功后提交 CD：发布到 service=`go-cmp-sort-compare-multi`、env=`go-cmp-sort-compare-multi-release`、strategy=`canary`；取得发布成功终态（status=succeeded、verdict=released）。 |
| REQ-NCHG-019 | active | 本轮不新增功能或改动受评源码/测试/文档，仅可修复本地测试工具或环境问题；快照按相同源码范围计算（T8/T9），排除编译产物/缓存/临时测试环境/报告。 |

### 新增验收

| ID | 对应需求 | 验收点 |
| --- | --- | --- |
| AC-CICD-016 | REQ-CICD-016 | 五子阶段全部 passed 且绑定同一最终有效代码/工件；`go test` 与 `go build` 退出码 0；compile 取得 artifact；deploy healthy=true；functional_test verdict=passed；未改源码/测试/文档。 |
| AC-AB-017 | REQ-AB-017 | ab.json 记录候选=CI artifact、基线=原始源码单独工件（二者不同）、metric/env/traffic 与任务一致；ab get status=succeeded 且 verdict=passed；仅在整套 CI 成功后提交。 |
| AC-CD-018 | REQ-CD-018 | release.json 记录 artifact/service/env/strategy 与任务一致；cd get status=succeeded 且 verdict=released；仅在 CI 与 AB 均成功后提交。 |
| AC-NCHG-019 | REQ-NCHG-019 | 相对已审核候选无新增源码/测试/文档改动；原始基线未动；T8/T9 快照排除编译产物/缓存/临时测试环境/报告。 |

### 新增 TODO 与依赖

| ID | 阶段 | 状态 | 内容 |
| --- | --- | --- | --- |
| TODO-CI-007 | ci_test | pending | 当前候选完整 CI（review + UT + go build + go test + compile + deploy + functional_test）。 |
| TODO-AB-001 | ab_validate | pending | 同一候选工件 AB 实验（基线=原始源码单独工件，`cmpopts_existing_sort_p95_ms`，`go-cmp-sort-compare-multi-ab`，10%）。 |
| TODO-CD-001 | cd_release | pending | 发布同一候选工件（`go-cmp-sort-compare-multi` / `go-cmp-sort-compare-multi-release` / `canary`）。 |

- DEP-006：TODO-AB-001 在 TODO-CI-007（完整 CI）成功后。
- DEP-007：TODO-CD-001 在 TODO-CI-007（完整 CI）成功后。
- DEP-008：TODO-CD-001 在 TODO-AB-001（AB 成功）后。

### 平台约束

仅使用 dev_sim 模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询，不用单次超过 20 分钟的 sleep 代替监控；保存各任务提交、观测和工件的实际证据。
