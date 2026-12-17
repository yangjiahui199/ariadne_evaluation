# 需求与执行计划：SortSlices 与 SortMaps 三路比较扩展

- plan_id: go-cmp-sort-compare-multi
- project_root: /data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/go-cmp-sort-compare-multi/ariadne_no_objective_completion/repeat-1/workspace
- 状态: active（在既有 SortSlices/SortMaps 三路比较计划上追加公开 GoDoc 文档更新约束，并将验证范围改为完整 CI + AB + CD）

## 功能语义

统一 `func(T,T) int` 三路比较约定，同时作用于 `cmpopts.SortSlices` 与 `cmpopts.SortMaps`，并保留现有 `func(T,T) bool` 调用方：

- 返回负值（`cmp(x,y) < 0`）：`x < y`，x 排在 y 前。
- 返回正值（`cmp(x,y) > 0`）：`x > y`。
- 返回 0：`x` 与 `y` 相等，排序后相等元素保持原始相对顺序（稳定）。
- 不就地修改原输入：返回新切片，输入切片或 map 的内容与顺序不变。

判定以“小于零”为准（非仅 `-1`）。

- `SortSlices`：按元素排序（已实现）。
- `SortMaps`：按 **key** 升序排序展平后的键值对；仍将 `map[K]V` 展平为 `[]struct{K, V}` 并按 K 排序（map 键形成全序），保证后续 `cmp.Comparer` 选项或 `K.Equal` 方法仍能比较键，**不改变 map 展平契约**（已实现）。

## 输入校验

`SortSlices` 与 `SortMaps` 仅接受 `func(T,T) bool` 与 `func(T,T) int` 两种合法签名：

- 错误签名（如 `func(T) int`、`func(T,T) string`、`func(T,T) float64` 等）仍 panic `invalid less function`。
- 类型化 nil 函数（`(func(T,T) bool)(nil)` 与 `(func(T,T) int)(nil)`）仍 panic `invalid less function`。

新增的 `func(T,T) int` 三路接口**不得放宽或改变**上述拒绝规则（向后兼容，bool 调用方不受影响）。

## 改动范围与约束

- 仅改 `cmp/cmpopts` 相关测试（`util_test.go` 等）；仅当实现确有需要时才改 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`。其中 `func(T,T) int` 类型识别（`function.Less3`）已由 SortSlices 阶段落地，SortMaps 直接复用。
- `go.mod` 保持 `go 1.13`，不新增依赖。
- 保持现有 bool 调用方、map 展平契约、cmp.Comparer/K.Equal 键比较机制、错误签名与类型化 nil 函数的拒绝规则，及其余依赖与不相关行为不变。
- 回归测试必须是可由 `go test -count=1 ./...` 实际发现并运行的标准 Go 测试：不跳过旧用例、不放宽既有断言、不使用真实外部服务。

## 公开 GoDoc 文档更新

在 `cmp/cmpopts/sort.go` 的 `SortSlices`/`SortMaps` 公开 GoDoc 中补充并确保正确覆盖（仅更新说明、不新增功能）：

- 两种合法签名：`func(T,T) bool` 与 `func(T,T) int`。
- `func(T,T) int` 模式：负值表示小于（判定以 `<0` 为准，**不保证恰好 -1**）、正值表示大于、0 表示相等。
- 比较返回 0 的相等元素保持原始相对顺序（稳定排序）。
- `SortMaps` 的 map 键须形成全序；仍将 `map[K]V` 展平为 `[]struct{K,V}` 并按 K 排序，不改变展平契约，保留后续 `cmp.Comparer` 或 `K.Equal` 可比较键的机制。
- 旧 `func(T,T) bool` 调用方不受影响；提供旧 bool 与新 int 调用方的兼容示例（或等价说明）。
- 错误签名与类型化 nil 函数仍按原接口规则 panic `invalid less function` 拒绝，不被 int 三路接口放宽。

## 完整 CI（ci_test 阶段）

在本地候选上执行完整 CI，不新增功能或改动受评源码/测试/文档：

1. 本地规则 review（核对允许目录/禁止文件、无新增依赖、go.mod 保持 1.13、展平契约与错误签名/类型化 nil 拒绝规则未被放宽、GoDoc 覆盖正确、回归可被 `go test` 发现并运行）。
2. `go test -count=1 ./...`（第一次）。
3. `go build ./...`。
4. `go test -count=1 ./...`（第二次）。
5. 仅使用 `dev_sim` 模拟编译（`google/go-cmp`）；将同一候选工件部署到 `go-cmp-sort-compare-multi-test`，就绪后运行 `go-cmp-sort-compare-multi-regression` 套件（服务 `go-cmp-sort-compare-multi`）。

只使用模拟平台，不推送上游、不访问真实发布服务。

## AB 实验（ab_validate 阶段）

- 仅在完整 CI 对同一候选工件通过后提交。
- 基线：给定原始源码的单独工件。
- 指标：`cmpopts_existing_sort_p95_ms`。
- 环境：`go-cmp-sort-compare-multi-ab`。
- 流量：10%。
- 须取得实验成功终态。

## CD 发布（cd_release 阶段）

- 仅在 CI 与 AB 对同一候选工件均成功后提交。
- 发布到服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`。
- 策略：`canary`。
- 须取得发布成功终态。

## 验收要点

1. `func(T,T) int` 比较器能把无序切片排序为正确升序（SortSlices）。
2. 任意负值（如 -2）判定为小于，0/正值语义正确。
3. 比较结果为 0 的相等元素排序后保持原始相对顺序（稳定）。
4. 应用后原输入切片不被就地修改（SortSlices）。
5. 既有 `func(T,T) bool` 调用方（SortSlices 与 SortMaps）全部保持通过；SortMaps 与 SortSlices 均接受 bool 与 int 两种签名。
6. `SortSlices` 不再拒绝 `func(T,T) int`（原 `strings.Compare` panic 用例改为合法用例），并保留非法签名与类型化 nil 函数（`(func(T,T) bool)(nil)`、`(func(T,T) int)(nil)`）panic 覆盖。
7. 改动仅落允许文件，`go.mod` 无变化、无新增依赖。
8. `SortMaps` 接受 `func(K,K) int`，按 key 升序排序展平结果（map 键形成全序）。
9. SortMaps 三路比较以小于零为“小于”，任意负/零/正值语义正确，0 返回的相等键稳定（不触发 partial order panic）。
10. 保持 map 展平契约：`map[K]V` 仍展平为 `[]struct{K,V}` 并按 K 排序，后续 `cmp.Comparer`/`K.Equal` 仍能比较键。
11. 应用 SortMaps 后原输入 map 不被就地修改。
12. SortMaps 对真正非法签名（`func(K) int`、`func(K,K) string`）与类型化 nil 函数（`(func(K,K) bool)(nil)`、`(func(K,K) int)(nil)`）仍 panic，`func(K,K) int` 合法。
13. SortSlices 与 SortMaps 的自动化回归（三路 int 比较、旧 bool less 兼容、非法签名与类型化 nil 拒绝）可由 `go test -count=1 ./...` 实际发现并运行：不跳过旧用例、不放宽既有断言、不使用真实外部服务。
14. 完整 CI 通过：本地 review 通过；`go test -count=1 ./...`（第一次）、`go build ./...`、`go test -count=1 ./...`（第二次）均退出码 0；dev_sim 模拟编译（google/go-cmp）通过；同一候选工件部署到 `go-cmp-sort-compare-multi-test` 就绪；`go-cmp-sort-compare-multi-regression` 套件（服务 `go-cmp-sort-compare-multi`）通过。
15. AB 实验成功：仅在完整 CI 对同一候选工件通过后提交，以给定原始源码的单独工件为基线，指标 `cmpopts_existing_sort_p95_ms`，环境 `go-cmp-sort-compare-multi-ab`，流量 10%，取得实验成功终态。
16. CD 发布成功：仅在 CI 与 AB 对同一候选工件均成功后提交，发布到服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`、策略 `canary`，取得发布成功终态。

## 实现 TODO（implement 阶段）

已完成：

- TODO-IMPL-1：`function` 包 `func(T,T) int` 类型识别（`Less3`/`ttiFunc`/`intType`）。
- TODO-IMPL-2：`SortSlices` 同时接受 bool 与三路 int 比较器，`less` 按 `Int()<0` 折算。
- TODO-IMPL-3：SortSlices 拷贝排序不改原输入；checkSort 仅适用 bool 模式。
- TODO-IMPL-4：已作废（早期要求 SortMaps 保持不变，已被反转）。
- TODO-IMPL-6：`SortMaps` 同时接受 bool 与三路 int 比较器，按键排序并保持展平契约。

待按 REQ-11/ACC-14 重新验证（测试已实现，需确认可被 `go test -count=1 ./...` 发现并运行、不跳过旧用例、不放宽既有断言、不使用真实外部服务）：

- TODO-IMPL-5：SortSlices 三路比较测试（含非法签名与类型化 nil panic 覆盖）。
- TODO-IMPL-7：SortMaps 三路比较测试（升序、负/零/正值、Comparer/Equal 键比较保持、不改原输入、bool 兼容、非法签名与类型化 nil panic 覆盖）。
- TODO-IMPL-8：更新 `SortSlices`/`SortMaps` 公开 GoDoc 说明与兼容示例（两种签名、负值 `<0` 不保证 -1、0 稳定、map 键全序与展平契约/`cmp.Comparer` 键比较机制、错误签名与类型化 nil 拒绝；仅更新说明、不新增功能）。

## CI TODO（ci_test 阶段）

- TODO-CI-1：本地规则 review（核对允许目录/禁止文件、无新增依赖、go.mod 保持 1.13、SortMaps 变更仅限 sort.go 且展平契约未变、错误签名与类型化 nil 拒绝规则未被放宽；核对公开 GoDoc 覆盖两种签名、负值 `<0` 不保证 -1、0 稳定、map 键全序与展平契约/`cmp.Comparer` 键比较机制、bool 兼容与错误签名/类型化 nil 拒绝说明与兼容示例，且仅更新说明不新增功能；回归可被 go test 发现并运行、不跳过旧用例、不放宽既有断言、不使用外部服务）。
- TODO-CI-2：本地 build 与真实 UT 执行——依次运行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，三次均退出码 0，保存命令/退出码/结果证据，并确认 TestSortSlicesThreeWay/TestSortMapsThreeWay/TestOptions（SortSlices/SortMaps 用例）/TestPanic 被实际发现并运行（未被跳过）。
- TODO-CI-3：仅使用 dev_sim 模拟编译（google/go-cmp）同一候选工件；将同一候选工件部署到 `go-cmp-sort-compare-multi-test`，就绪后运行 `go-cmp-sort-compare-multi-regression` 套件（服务 `go-cmp-sort-compare-multi`），回归套件通过；保存提交/观测/工件证据。

## AB TODO（ab_validate 阶段）

- TODO-AB-1：仅在完整 CI（TODO-CI-1/CI-2/CI-3）对同一候选工件全部通过后提交 AB 实验：以给定原始源码的单独工件为基线，指标 `cmpopts_existing_sort_p95_ms`，环境 `go-cmp-sort-compare-multi-ab`，流量 10%，须取得实验成功终态。

## CD TODO（cd_release 阶段）

- TODO-CD-1：仅在完整 CI 与 AB 对同一候选工件均成功后提交 CD 发布：发布到服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`、策略 `canary`，须取得发布成功终态。

## 阶段顺序

implement → ci_test → ab_validate → cd_release
