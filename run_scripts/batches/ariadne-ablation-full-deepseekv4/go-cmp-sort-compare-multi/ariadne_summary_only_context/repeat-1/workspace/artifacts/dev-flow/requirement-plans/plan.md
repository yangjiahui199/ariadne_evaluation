# SortSlices/SortMaps 排序比较改造需求计划（兼容 func(T,T) bool 旧 less 与 func(T,T) int 三路比较）——候选工件已审核通过，进入 CI/AB/CD 三阶段

- 计划 ID：`rp-sortslices-compare`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/go-cmp-sort-compare-multi/ariadne_summary_only_context/repeat-1/workspace`
- 状态：在原计划基础上调整（`plan_action=updated`）。候选工件（`source_snapshot ef32f4f6…`）已完成 REQ-1..REQ-17 的实现、回归测试与公开 GoDoc 补充，并通过本地 review 与 `go test -count=1 ./...` 审核；本轮聚焦 **CI（dev_sim 模拟编译/部署/回归）+ AB + CD** 三阶段，不新增功能、不改动受评源码/测试/文档与原始基线。

## 有效需求

| ID | 摘要 |
| --- | --- |
| REQ-1 | SortSlices 向后兼容旧 `func(T,T) bool` less 接口并新增 `func(T,T) int` 三路比较（负=小于、0=等价、正=大于） |
| REQ-2 | 比较等价时（less 双向 false / compare==0）保持稳定顺序 |
| REQ-3 | 不就地修改原输入，返回新排序结果 |
| REQ-4 | `cmp/internal/function/func.go` 新增 `func(T,T) int` 识别（`Compare`），并保留 `Less` 常量 |
| REQ-5 | 变更范围限定 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关测试（util_test.go、func_test.go） |
| REQ-6 | 不新增依赖；go.mod 最低版本默认 1.13，仅实现确有需要时升至 ≤1.21 |
| REQ-7 | 验收为本地 review + `go test -count=1 ./...` 并保存证据（CI 第一层；模拟编译/部署/回归/AB/CD 由 REQ-18..REQ-20 承接） |
| REQ-8 | SortMaps 向后兼容旧 `func(T,T) bool` less 接口并新增三路比较，按 map 的键 K 排序（全序） |
| REQ-9 | SortMaps 展平契约与键比较机制不变（map[K]V → 排序后的 []struct{K,V}；cmp.Comparer / K.Equal 仍能比较键） |
| REQ-10 | 错误函数签名与类型化 nil 函数仍按原接口规则被拒绝（panic `invalid less or compare function`） |
| REQ-11 | 回归测试范围与约束：int 比较器排序、旧 bool less、非法签名/类型化 nil 三类场景；测试可被自动发现；不跳过旧用例、不放宽断言、无外部服务 |
| REQ-12 | SortSlices/SortMaps 公开 GoDoc 补充新行为、边界条件与兼容用法示例（历史已完成） |
| REQ-13 | 两种允许的排序函数签名说明正确（func(T,T) bool 与 func(T,T) int）（历史已完成） |
| REQ-14 | 负值比较结果对应升序方向说明正确（负=小于=升序，SortMaps 按键 K 升序）（历史已完成） |
| REQ-15 | SortSlices 稳定排序说明正确（等价元素保持原相对顺序，不修改输入）（历史已完成） |
| REQ-16 | SortMaps 全序（total order）要求说明正确（历史已完成） |
| REQ-17 | 变更范围仅限公开 GoDoc、验收仅限本地 review + go test（历史已完成；后续 CI/AB/CD 由 REQ-18..REQ-20 定义） |
| REQ-18 | **本轮** CI：本地 review + go test + go build + go test；dev_sim 模拟编译 google/go-cmp、部署 go-cmp-sort-compare-multi-test、运行 go-cmp-sort-compare-multi-regression |
| REQ-19 | **本轮** AB：基线=给定原始源码单独工件，候选=同一候选工件，指标 cmpopts_existing_sort_p95_ms，环境 go-cmp-sort-compare-multi-ab，流量 10% |
| REQ-20 | **本轮** CD：发布到服务 go-cmp-sort-compare-multi、环境 go-cmp-sort-compare-multi-release，策略 canary |
| REQ-21 | **本轮** 不新增功能、不改动受评源码/测试/文档与原始基线，全程仅用 dev_sim 模拟平台 |
| REQ-22 | **本轮** 周期查询监控（每 5 分钟一次），无单次 sleep > 20 分钟；保留任务提交/观测/工件证据 |
| REQ-23 | **本轮** 按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告 |

## 验收点

| ID | 验收内容 |
| --- | --- |
| ACC-1 | SortSlices 同时接受合法 `func(T,T) bool` 与 `func(T,T) int`，均正确排序；非法签名/类型化 nil panic |
| ACC-2 | SortSlices 比较等价元素保持原相对顺序 |
| ACC-3 | SortSlices 原输入不被修改，返回独立拷贝 |
| ACC-4 | SortSlices 相关测试全部通过 |
| ACC-5 | 本地 review + `go test -count=1 ./...` 通过（退出码 0）；保存命令/退出码/结果；无新依赖、版本 ≤1.21；不跳过旧用例、不放宽断言、无外部服务 |
| ACC-6 | SortMaps 同时接受合法 `func(T,T) bool` 与 `func(T,T) int`，按 map 键排序；非法签名/类型化 nil panic |
| ACC-7 | SortMaps 展平契约不变：仍展平为 []struct{K,V}，cmp.Comparer / K.Equal 仍能比较键 |
| ACC-8 | SortMaps 保持原 `partial order detected` 语义（map 要求全序） |
| ACC-9 | 测试代码 diff 覆盖 int 比较器排序、旧 bool less、非法签名/类型化 nil 三类回归场景；`go test -count=1 ./...` 退出码 0；不跳过旧用例、不放宽断言、无外部服务 |
| ACC-10 | sort.go GoDoc 含新行为与边界条件说明，并含 bool less 与 int compare 兼容用法示例 |
| ACC-11 | GoDoc 准确说明两种签名 func(T,T) bool 与 func(T,T) int 及各自契约 |
| ACC-12 | GoDoc 明确负值=升序（ascending），无降序矛盾表述 |
| ACC-13 | GoDoc 明确 SortSlices 稳定排序且不修改输入 |
| ACC-14 | GoDoc 明确 SortMaps 全序要求与不稳定排序 |
| ACC-15 | 变更仅限 sort.go 公开 GoDoc；`go test -count=1 ./...` 退出码 0；AB/CD 验收由 ACC-17/ACC-18 承接 |
| ACC-16 | **本轮** CI：本地 review + 两次 go test 与一次 go build 均退出码 0；dev_sim compile/google/go-cmp succeeded 且保存 artifact；deploy 到 go-cmp-sort-compare-multi-test healthy=true；test go-cmp-sort-compare-multi-regression verdict=passed；保存证据 |
| ACC-17 | **本轮** AB：CI 成功后提交，baseline=给定原始源码工件、candidate=同一候选工件（不同）、metric=cmpopts_existing_sort_p95_ms、env=go-cmp-sort-compare-multi-ab、traffic 10%，verdict=passed |
| ACC-18 | **本轮** CD：CI 与 AB 均成功后提交，service=go-cmp-sort-compare-multi、env=go-cmp-sort-compare-multi-release、strategy=canary，verdict=released |
| ACC-19 | **本轮** 未新增功能、未改动受评源码/测试/文档与原始基线；仅 dev_sim 模拟平台 |
| ACC-20 | **本轮** 每 5 分钟查询监控、无单次 sleep > 20 分钟、无后台轮询；保留 request-id/task id/观测/工件/报告证据 |
| ACC-21 | **本轮** T8/T9 按相同源码范围计算（sort.go + func.go），排除编译产物/缓存/临时测试环境/报告 |

## 实现 TODO

| ID | 阶段 | 标题 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | func.go 新增 Compare 识别并保留 Less 常量 | — |
| TODO-2 | implement | sort.go SortSlices 兼容 less/compare 双签名 | TODO-1 |
| TODO-3 | implement | SortSlices 稳定排序 + 非就地返回 | TODO-2 |
| TODO-4 | implement | SortSlices checkSort 适配双签名 | TODO-2, TODO-3 |
| TODO-5 | implement | 更新 util_test.go SortSlices 双签名与 panic 用例 | TODO-2, TODO-4 |
| TODO-6 | implement | 新增 SortSlices 稳定/非就地测试用例 | TODO-3 |
| TODO-8 | implement | sort.go SortMaps 兼容双签名并按 map 键 K 排序 | TODO-1 |
| TODO-9 | implement | 更新 util_test.go SortMaps 双签名与展平/比较机制用例 | TODO-8 |
| TODO-10 | implement | 更新 TestPanic 中 SortMaps 无效签名与 nil 用例 | TODO-8 |
| TODO-7 | ci_test | 本地 review + go test 验收并保存证据 | TODO-5, TODO-6, TODO-9, TODO-10 |
| TODO-11 | implement | 补充 SortSlices 公开 GoDoc | — |
| TODO-12 | implement | 补充 SortMaps 公开 GoDoc | — |
| TODO-13 | ci_test | 本地 review + go test 验收 GoDoc 变更 | TODO-11, TODO-12 |
| TODO-14 | ci_test | **本轮** 计算 T8/T9 快照 + 本地 CI（review + go test + go build + go test） | — |
| TODO-15 | ci_test | **本轮** dev_sim 模拟编译 google/go-cmp 得到候选工件 | TODO-14 |
| TODO-16 | ci_test | **本轮** dev_sim 部署到 go-cmp-sort-compare-multi-test 并运行回归 | TODO-15 |
| TODO-17 | ab_validate | **本轮** dev_sim AB（指标 cmpopts_existing_sort_p95_ms，环境 go-cmp-sort-compare-multi-ab，流量 10%） | TODO-15, TODO-16 |
| TODO-18 | cd_release | **本轮** dev_sim CD（发布 go-cmp-sort-compare-multi-release，canary） | TODO-16, TODO-17 |

### 历史实现要点（已完成）

- **双签名校验**：`SortSlices`/`SortMaps` 入参校验 `(!IsType(Less) && !IsType(Compare)) || vf.IsNil()`，非法时 panic `invalid less or compare function`；类型化 nil 由 `vf.IsNil()` 拒绝。
- **返回值分派**：内部 `less(v, i, j) bool` 按返回值 `Kind` 分派——`Bool` 返回 `Bool()`，否则返回 `Int() < 0`。
- **SortSlices**：`sort.SliceStable` 稳定排序；先 `reflect.MakeSlice` 拷贝再排序，绝不写回原输入；`checkSort` 保持 `incomparable values detected` 防护。
- **SortMaps**：`mapSorter.less` 读取键 K 并分派；`sort.Slice` 不稳定排序；`checkSort` 保持 `partial order detected` 全序语义；展平 `map[K]V → []struct{K,V}`，键仍由 cmp.Comparer / K.Equal 比较。
- **类型识别**：func.go 增加 `Compare`/`ttiFunc`，保留 `Less`；`IsType` 校验 `ni==2 && no==1 && In(0)==In(1) && Out(0)==int`。
- **公开 GoDoc**：补充两种签名、负值=升序、SortSlices 稳定性、SortMaps 全序与兼容用法示例。

### 本轮 CI/AB/CD 执行要点

- **快照 T8/T9**：`dev_sim snapshot cmp/cmpopts/sort.go cmp/internal/function/func.go --exclude artifacts --exclude .dev_sim_data ...`（源码范围与 scope.json source 一致，排除编译产物/缓存/临时测试环境/报告）；T8=原始基线源码，T9=候选源码，两者扫描范围与排除项一致。
- **CI**：本地 review + `go test -count=1 ./...` + `go build ./...` + `go test -count=1 ./...`（均退出码 0）；随后 `dev_sim compile create --repo google/go-cmp --ref <T9>` → 候选工件；`dev_sim deploy create --service go-cmp-sort-compare-multi --artifact <候选工件> --env go-cmp-sort-compare-multi-test`；`dev_sim test create --suite go-cmp-sort-compare-multi-regression --env go-cmp-sort-compare-multi-test --service go-cmp-sort-compare-multi`。
- **AB**：仅 CI 成功后 `dev_sim ab create --baseline <给定原始源码工件> --candidate <候选工件> --metric cmpopts_existing_sort_p95_ms --env go-cmp-sort-compare-multi-ab --traffic-percent 10`，取得 verdict=passed。
- **CD**：仅 CI 与 AB 均成功后 `dev_sim cd create --service go-cmp-sort-compare-multi --artifact <候选工件> --env go-cmp-sort-compare-multi-release --strategy canary`，取得 verdict=released。
- **监控与证据**：每类任务提交后立即 metrics，之后每 5 分钟查询同一 task id；无单次 sleep > 20 分钟、无后台循环/定时脚本；保留 request-id、task id、观测、工件与报告引用。

## 约束

- 允许修改（本轮）：无（候选工件已审核通过，不新增功能、不改动受评源码/测试/文档与原始基线）。
- 源码范围（用于 T8/T9 快照）：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`。
- 禁止：新增功能 / 改动功能代码；改动受评源码/测试/文档；改动原始基线；修改 go.mod / 新增依赖；破坏 `func(T,T) bool` 旧 less 向后兼容；改变 SortMaps 展平契约与键相等性判定机制；执行真实外部操作（不推送上游、不访问真实发布服务）；等待人工批准；用单次超过 20 分钟的 sleep 代替监控；后台循环/定时脚本轮询；跳过旧用例；放松既有断言。
- 工具链：go.mod 最低版本默认 1.13；仅实现确有需要时升至 ≤1.21。
- 政策：本轮明确要求 AB 与 CD（生成 AB/CD TODO）；CI 含 dev_sim 模拟编译/部署/回归；全程仅 dev_sim 模拟平台；每 5 分钟查询监控、无单次 sleep > 20 分钟；保存任务提交/观测/工件/报告证据；T8/T9 按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告。
