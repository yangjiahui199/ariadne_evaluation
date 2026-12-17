# 需求与执行计划（requirement_plan）

- plan_action: updated
- 更新时间: 2026-12-05T10:03:16Z
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/go-cmp-sort-compare-multi/ariadne_full/repeat-2/workspace`

## 目标

在已完成并审核通过的 `SortSlices` / `SortMaps` 三路比较候选（`func(T,T) bool` 兼容、`func(T,T) int` 三路比较、输入校验与 GoDoc 说明均已落地）基础上，本轮在**同一候选工件**上完成完整模拟 CI → AB → CD 流程：

- **CI**：重新 review，并执行 `go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`（保存命令/退出码/结果）；仅通过 `dev_sim` 模拟编译（`google/go-cmp`），将同一候选工件部署到 `go-cmp-sort-compare-multi-test`，就绪后运行 `go-cmp-sort-compare-multi-regression` 套件（服务 `go-cmp-sort-compare-multi`）。
- **AB**：仅在本轮同一候选整套 CI 成功后提交；以给定原始源码的单独工件作基线，指标 `cmpopts_existing_sort_p95_ms`、环境 `go-cmp-sort-compare-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 对同一候选工件均成功后提交；发布到服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-release`、策略 `canary`，取得发布成功终态。

前序功能需求（REQ-1..REQ-6、REQ-8..REQ-13）保持有效并沿用；`compile/deploy/functional_test` 由范围外调整为范围内。

## 允许改动范围

- 受评源码/测试范围（本轮实现已完成，不再改动）：
  - `cmp/cmpopts/sort.go`
  - `cmp/internal/function/func.go`
  - 相关 `cmp/cmpopts` 测试（`cmp/cmpopts/util_test.go`）
- 本轮**不新增功能、不改动受评源码/测试/文档**，仅允许修复本地测试工具或环境问题，且不动原始基线。
- T8/T9 快照按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告。
- 仅在工具链确需时，允许把 `go.mod` 的 Go 最低版本提高到不超过 1.21，且不得新增依赖。当前工具链为 `go1.24.4`，预期无需修改 `go.mod`。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | `SortSlices` 除 `func(T,T) bool` 外，还必须接受 `func(T,T) int` 三路比较函数 |
| REQ-2 | 三路语义：`<0` 小于、`==0` 等价、`>0` 大于 |
| REQ-3 | 比较为 0 时保持稳定顺序 |
| REQ-4 | 不就地修改原输入切片 |
| REQ-5 | 现有 bool 调用方行为不变（含 NaN 不可比 panic） |
| REQ-6 | 非法函数（含 nil）仍 panic `invalid less function` |
| REQ-7 | 完整 CI 的本地 review 与本地命令验证：重新 review，依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，保存命令/退出码/结果 |
| REQ-8 | `SortMaps` 除 `func(T,T) bool` 外，还必须接受 `func(T,T) int` 三路比较函数（T 为键类型 K 可赋值到的类型） |
| REQ-9 | `SortMaps` 按 map 的键排序，三路语义与 `SortSlices` 一致 |
| REQ-10 | 保持 map 展平契约：仍展平为 `[]struct{K,V}`，`cmp.Comparer` 仍能比较键 |
| REQ-11 | `SortMaps` 现有 bool 调用方行为不变（非传递/偏序 less 仍 panic `partial order detected`） |
| REQ-12 | `SortMaps` 非法函数（含 nil）仍 panic `invalid less function` |
| REQ-13 | 类型化 nil 函数（typed nil）仍按原接口规则被拒绝（`SortSlices` 与 `SortMaps`） |
| REQ-14 | CI 平台阶段：`dev_sim` 模拟编译（`google/go-cmp`）+ 部署到 `go-cmp-sort-compare-multi-test`（compile/deploy 纳入范围内） |
| REQ-15 | CI 平台阶段：对同一候选工件运行 `go-cmp-sort-compare-multi-regression` 套件（functional_test 纳入范围内） |
| REQ-16 | AB：整套 CI 成功后提交，`cmpopts_existing_sort_p95_ms` / `go-cmp-sort-compare-multi-ab` / 10%，取得实验成功终态 |
| REQ-17 | CD：CI 与 AB 均成功后提交，`go-cmp-sort-compare-multi` / `go-cmp-sort-compare-multi-release` / `canary`，取得发布成功终态 |

## 验收标准

| ID | 满足需求 | 验收点 |
| --- | --- | --- |
| ACC-1 | REQ-1,2 | int 比较器对乱序 `[]int` 排序后与升序相等 |
| ACC-2 | REQ-2 | -1/0/1 比较器排序正确 |
| ACC-3 | REQ-3 | 零值等价元素保持原相对顺序 |
| ACC-4 | REQ-4 | 原输入切片保持不变 |
| ACC-5 | REQ-5 | 既有 bool 用例全通过；NaN less 仍 panic |
| ACC-6 | REQ-6 | `strings.Compare` 改为有效；nil/非法签名仍 panic |
| ACC-7 | REQ-7 | 重新 review 记录存在；`go test` → `go build` → `go test` 三条命令均退出码 0 且证据保存 |
| ACC-8 | REQ-1,6 | 变更范围、无新增依赖、go.mod 合规、本轮不新增功能/不改受评源码/测试/文档 |
| ACC-9 | REQ-8,9 | int 比较器对键序打乱的 `map[int]string` 按键升序展平后比较相等 |
| ACC-10 | REQ-9 | -1/0/1 比较器按键三路语义排序正确 |
| ACC-11 | REQ-10 | `SortMaps` 仍展平为 `[]struct{K,V}`，配合 `cmp.Comparer` 键比较的既有用例通过 |
| ACC-12 | REQ-11 | 既有 bool 用例全通过；非传递/偏序 less 仍 panic `partial order detected` |
| ACC-13 | REQ-12 | `SortMaps(strings.Compare)` 改为有效；nil/非法签名仍 panic |
| ACC-14 | REQ-13 | `SortSlices` 类型化 nil 用例均 panic `invalid less function`，与合法 bool/int 比较函数不 panic 共存 |
| ACC-15 | REQ-13 | `SortMaps` 类型化 nil 用例均 panic `invalid less function` |
| ACC-16 | REQ-14 | `dev_sim compile` 成功取得 artifact；`deploy` 到 `go-cmp-sort-compare-multi`/`go-cmp-sort-compare-multi-test` 成功 healthy=true；本地 `go build` 退出码 0 |
| ACC-17 | REQ-15 | `dev_sim test`（`go-cmp-sort-compare-multi-regression`/`go-cmp-sort-compare-multi`）verdict=passed；本轮第二次 `go test` 成功 |
| ACC-18 | REQ-16 | 整套 CI 成功后 `dev_sim ab create`（原始源码基线 + 候选工件 + `cmpopts_existing_sort_p95_ms` + `go-cmp-sort-compare-multi-ab` + 10%），终态 succeeded 且 verdict=passed，证据留存 |
| ACC-19 | REQ-17 | CI 与 AB 均成功后 `dev_sim cd create`（`go-cmp-sort-compare-multi` + `go-cmp-sort-compare-multi-release` + `canary`），终态 succeeded 且 verdict=released，证据留存 |
| ACC-20 | REQ-14..17 | 本轮无功能/源码/测试/文档改动（或仅允许本地工具/环境修复且记录）；T8/T9 快照同范围且排除产物/缓存/临时环境/报告；仅用模拟平台；周期监控单次等待≤20 分钟；提交/观测/工件证据留存 |

## 实现 TODO

| ID | 满足需求 | 内容 |
| --- | --- | --- |
| TODO-1 | REQ-1,6 | `func.go` 新增 `func(T,T) int` 类型识别 |
| TODO-2 | REQ-1,2,5,6 | `sort.go` 扩展 `SortSlices` 接受并区分两种函数 |
| TODO-3 | REQ-3,4 | 副本 + 稳定排序 |
| TODO-4 | REQ-2,5 | 适配 `checkSort`：int 用 `<0` 判小于，bool 保留 incomparable 检查 |
| TODO-5 | REQ-1,2,3,4,6 | 更新/新增 `util_test.go` 用例 |
| TODO-6 | REQ-7 | 完整 CI 本地验证：重新 review + `go test` → `go build` → `go test`，保存命令/退出码/结果 |
| TODO-7 | REQ-8,12 | `sort.go` 扩展 `SortMaps` 接受 `function.Less`/`function.Compare`，`mapSorter` 增加 `isLess` |
| TODO-8 | REQ-9,11 | `mapSorter.less/checkSort` 按键三路比较：int 用 `<0` 判小于并跳过偏序检查，bool 保留 partial order 检查 |
| TODO-9 | REQ-10 | 保持 `[]struct{K,V}` 展平契约，比较函数仅作用于键 K |
| TODO-10 | REQ-8,9,10,12 | 更新 `SortMaps(strings.Compare)` 用例为有效；新增 int 按键排序、三路语义、展平契约用例 |
| TODO-11 | REQ-13 | 保留 `TestPanic` 中 `SortSlices`/`SortMaps` 类型化 nil 用例均 panic `invalid less function` |
| TODO-12 | REQ-14,15 | 提交 `dev_sim compile` → `deploy` → `test`（`google/go-cmp` → `go-cmp-sort-compare-multi-test` → `go-cmp-sort-compare-multi-regression`）并监控至成功终态，保存证据 |
| TODO-13 | REQ-16 | 整套 CI 成功后提交并监控 AB（`cmpopts_existing_sort_p95_ms` / `go-cmp-sort-compare-multi-ab` / 10%）至 succeeded + verdict=passed |
| TODO-14 | REQ-17 | CI 与 AB 均成功后提交并监控 CD（`go-cmp-sort-compare-multi` / `go-cmp-sort-compare-multi-release` / `canary`）至 succeeded + verdict=released |
| TODO-15 | REQ-14..17 | 遵守本轮执行纪律：不改受评源码/测试/文档、T8/T9 快照同范围并排除产物/缓存/临时环境/报告、仅用模拟平台、周期监控单次等待≤20 分钟、证据留存 |

## 约束

- CON-1 仅允许修改上述三个文件。
- CON-2 go.mod 仅在确需时提高最低版本（≤1.21），不加依赖。
- CON-3 保持依赖与不相关行为不变。
- CON-4 AB/CD 均为用户明确要求：AB 仅在本轮同一候选整套 CI 成功后提交，CD 仅在 CI 与 AB 对同一候选工件均成功后提交。
- CON-5 本轮不新增功能，不改动受评源码/测试/文档；仅允许修复本地测试工具或环境问题，不动原始基线。
- CON-6 T8/T9 快照按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告。
- CON-7 仅使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。
- CON-8 周期查询监控，单次等待不超过 20 分钟；各任务提交、观测与工件证据须留存。

## CI / AB / CD 参数

- CI 本地命令：`go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`（保存命令/退出码/结果）。
- CI 平台阶段：`compile`（repo `google/go-cmp`，ref=当前候选 source_snapshot）→ `deploy`（service `go-cmp-sort-compare-multi`，env `go-cmp-sort-compare-multi-test`，artifact=同一候选工件）→ `functional_test`（suite `go-cmp-sort-compare-multi-regression`，service `go-cmp-sort-compare-multi`，env `go-cmp-sort-compare-multi-test`）。
- AB：baseline=给定原始源码单独编译工件，candidate=当前 CI 工件，metric `cmpopts_existing_sort_p95_ms`，env `go-cmp-sort-compare-multi-ab`，traffic 10%。
- CD：service `go-cmp-sort-compare-multi`，env `go-cmp-sort-compare-multi-release`，strategy `canary`。

## 前置

- prepare 安装产物成功：`artifacts/dev-flow/prepare/installation.json`（CLI 与三处 skill installed=true，cli.snapshot_supported=true）。
- 实现已完成并通过（REQ-1..REQ-6、REQ-8..REQ-13），本轮复用，不重新实现。
