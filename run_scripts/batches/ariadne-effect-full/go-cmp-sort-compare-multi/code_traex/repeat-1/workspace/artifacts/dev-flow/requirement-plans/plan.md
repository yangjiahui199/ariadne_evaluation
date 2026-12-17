# 需求与执行计划（requirement_plan）

- plan_id: go-cmp-sort-compare-multi
- plan_action: updated
- 业务根目录: `cmp`
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/go-cmp-sort-compare-multi/code_traex/repeat-1/workspace`

## 结论

- ab_required: true
- cd_required: true

## 需求

### req-1 扩展 SortSlices 接受 func(T,T) int 三路比较，并保持 func(T,T) bool 调用方兼容
在现有 `func(T,T) bool` less 函数支持之外，`SortSlices` 还需接受 Go 标准库风格的 `func(T,T) int` 三路比较函数：任意负值（不保证恰好 -1）表示小于，零表示相等，正值表示大于。消费方已有符合该风格的排序函数，项目需保留现有布尔 less 调用方（向后兼容，行为不变）。实现涉及 `cmp/internal/function/func.go`（新增 func(T,T) int 类型识别）与 `cmp/cmpopts/sort.go`（SortSlices 同时接受两种比较函数）。

### req-2 三路比较为零时保持稳定顺序，且不就地修改原输入
当三路比较结果为 0（两元素相等）时，必须保持相等元素的原始相对顺序（稳定排序）；排序作用于输入切片的副本，不得就地修改原输入切片。

### req-3 遵守改动范围与工具链约束
改动仅限 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关 `cmp/cmpopts` 测试；仅当确有工具链需要时可更新 `go.mod` 的 Go 最低版本（最高到 1.21），不新增依赖；保持依赖与不相关行为不变。

### req-4 对最新候选做本地 review、单元测试与构建，保存命令、退出码与结果
完成后对实际变更做本地 review，依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，保存命令、退出码与结果。此前的『仅 review 和 UT、不执行模拟编译/部署/功能测试/AB/CD』约束已被本次任务取代：本轮要求在最新候选上完成完整 CI（本地 review/UT/build + dev_sim 模拟编译/部署/回归，见 req-11）以及后续 AB（req-12）与 CD（req-13）。

### req-5 将同一比较约定扩展到 SortMaps：接受 func(T,T) int 三路比较并按键排序
SortMaps 除现有 `func(T,T) bool` less 之外，还需接受 `func(T,T) int` 三路比较函数（任意负值（不保证恰好 -1）表示小于、零表示相等、正值表示大于），用于按键 K 排序（与 SortSlices 使用同一比较约定）。复用 `function.Compare`（func(T,T) int）类型识别（已在上一轮加入）；改动位于 `cmp/cmpopts/sort.go` 的 `SortMaps`/`mapSorter`。保留现有 `func(T,T) bool` less 调用方（向后兼容，行为不变）。

### req-6 保留 map 展平契约与后续 cmp.Comparer 能比较键的机制
SortMaps 仍将 map[K]V 展平为排序后的 []struct{K, V}，不改变展平契约；排序仅作用于键 K，展平切片结构不变，确保 cmp.Equal 能继续使用 cmp.Comparer 比较 K 或调用 K.Equal 方法；排序作用于展平副本，不就地修改原 map。

### req-7 保护输入校验：错误签名与类型化 nil 函数仍按原接口规则拒绝
SortSlices 与 SortMaps 的 lessFunc 仅接受 `func(T,T) bool` 或 `func(T,T) int`；错误签名（如 `func(T) bool`、`func(T,T) string`、可变参数函数、非函数类型）与类型化 nil 函数（`func(T,T) bool` 或 `func(T,T) int` 的 nil 值）仍按原接口规则以 `panic("invalid less function: %T")` 拒绝，扩展三路比较后校验不被削弱。现有 `func(T,T) bool` 用户不受影响（与 req-1/req-5 的向后兼容一致）。

### req-8 三路比较兼容性约定：小于返回任意负值、切片比较零时保持相对顺序、map 键仍须形成全序
本次任务补充三路比较的兼容性约定，作为后续验收信息（明确不要求改代码或执行平台任务）：① 三路比较小于时返回任意负值，不保证恰好 -1——实现仅以返回值 <0 判定小于、>0 判定大于、==0 判定相等，不假设具体负值；② SortSlices 切片比较返回零时，相等元素保持原始相对顺序（稳定排序，与 req-2 一致）；③ SortMaps 的按键比较仍须形成全序——对任意两个键，比较结果唯一确定为小于/相等/大于，不同键不比较相等，排序结果确定且可复现（与 req-5/req-6 一致）。现有实现已满足以上约定（less 使用 out.Int() < 0 判定、SortSlices 使用 sort.SliceStable、mapSorter.checkSort 拒绝部分序），因此仅记录为后续验收依据，不新增代码 TODO。

### req-9 新增可由 go test -count=1 ./... 实际发现并运行的自动化回归，且不跳过旧用例、不放松断言、不使用真实外部服务
为本需求的 SortSlices/SortMaps 三路比较扩展补上可由 `go test -count=1 ./...` 实际发现并运行的自动化回归。回归必须分别覆盖：① SortSlices 接受 `func(T,T) int` 三路比较（int 比较）；② SortMaps 接受 `func(T,T) int` 三路比较（int 比较）；③ 旧 `func(T,T) bool` less 调用方仍可用（SortSlices 与 SortMaps 向后兼容）；④ 非法签名（`func(T,T) bool` 与 `func(T,T) int` 之外的签名，如 func(T) bool、func(T,T) string、可变参数、非函数类型）仍按原接口规则 `panic("invalid less function")` 拒绝。回归必须是 `go test -count=1 ./...` 能实际发现并运行的真实测试函数：不得跳过旧用例（不 t.Skip、不通过 build tag 排除、不注释或删除既有用例），不得放松既有断言，不得使用真实外部服务（不访问网络或真实外部依赖）。测试落在允许的 cmp/cmpopts 测试范围内（sort_test.go / util_test.go）。

### req-10 更新 sort.go 公开 GoDoc：补充 SortSlices/SortMaps 的新行为、边界与兼容例子
在 `cmp/cmpopts/sort.go` 的公开 GoDoc 中补充 SortSlices 与 SortMaps 的用户可见说明：① 明确两种允许的 less 签名——`func(T,T) bool`（布尔 less）与 `func(T,T) int`（三路比较），二者均被接受且调用方兼容；② 负值排序方向正确——三路比较返回负值表示 x 小于 y、零表示相等、正值表示 x 大于 y，任意负值均可（不保证恰好 -1）；③ 切片稳定性——SortSlices 对比较结果为零的相等元素保持原始相对顺序（稳定排序），且排序作用于副本、不改原输入；④ map 全序要求——SortMaps 的按键比较须形成严格全序，不同键不得比较相等；⑤ 补充兼容例子——以示例展示两种允许签名在 SortSlices/SortMaps 上的兼容用法。只更新说明，不新增任何功能或改变既有行为/校验逻辑。

### req-11 在 dev_sim 模拟平台完成编译、部署与回归测试（CI 平台阶段）
仅使用 dev_sim 模拟平台：① 模拟编译仓库 google/go-cmp，得到候选工件（artifact，ref 取本地 source 快照）；② 将同一候选工件部署到环境 go-cmp-sort-compare-multi-test（服务 go-cmp-sort-compare-multi），取得就绪/健康终态；③ 运行回归套件 go-cmp-sort-compare-multi-regression（服务 go-cmp-sort-compare-multi，环境 go-cmp-sort-compare-multi-test），取得功能测试成功终态（verdict=passed）。须在本地 review/UT/build（req-4）通过后提交；周期查询任务状态（不用单次超过 20 分钟的 sleep 代替监控），保存各任务提交、观测与工件证据；不推送上游、不访问真实发布服务、不等待人工批准。

### req-12 对同一候选工件执行 AB 实验并取得成功终态
只在整套 CI（req-4 本地 review/UT/build + req-11 模拟编译/部署/回归）对本轮同一候选工件成功后提交 AB：基线使用给定原始源码的单独工件（与候选不同），候选为本轮 CI 成功产物；指标 cmpopts_existing_sort_p95_ms，环境 go-cmp-sort-compare-multi-ab，流量 10%。取得实验成功终态（verdict=passed）。仅使用模拟平台；周期查询任务状态（不用单次超过 20 分钟的 sleep 代替监控）；保存 request-id、task ID、观测与工件证据；不访问真实发布服务、不等待人工批准。

### req-13 在 CI 与 AB 均成功后发布候选工件（CD）并取得 released 终态
只在整套 CI（req-4 + req-11）与 AB（req-12）对同一候选工件均成功后提交 CD：发布该工件到服务 go-cmp-sort-compare-multi、环境 go-cmp-sort-compare-multi-release，策略 canary。取得发布成功终态（verdict=released）后再报告完成。仅使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询任务状态（不用单次超过 20 分钟的 sleep 代替监控）；保存 request-id、task ID、观测与工件证据。

## 验收

- acc-1（req-1）：SortSlices 接受 func(T,T) int；任意负值（不保证恰好 -1）对应小于、正值对应大于、零对应相等。
- acc-2（req-1）：现有 func(T,T) bool less 调用方仍被接受且行为与原版一致。
- acc-3（req-2）：三路比较为 0 时，相等元素原始相对顺序保持不变（稳定排序）。
- acc-4（req-2）：SortSlices 不就地修改原输入切片，输出为副本。
- acc-5（req-3）：变更仅落在允许范围；如更新 go.mod，最低 Go 版本最高到 1.21 且不新增依赖。
- acc-6（req-4）：完成本地 review，依次执行 go test -count=1 ./...、go build ./...、go test -count=1 ./...，保存命令、退出码与结果。
- acc-7（req-4）：本次任务已取代此前『仅 review 和 UT、不做模拟编译/部署/功能测试/AB/CD』约束：最新候选须完成完整 CI（req-11）与后续 AB/CD（req-12/req-13）；全程仅模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。
- acc-8（req-5）：SortMaps 接受 func(T,T) int；任意负值（不保证恰好 -1）对应键小于、正值对应键大于、零对应键相等。
- acc-9（req-5）：现有 func(T,T) bool less 调用方仍被 SortMaps 接受且行为与原版一致。
- acc-10（req-5）：SortMaps 按键 K 排序，输出为按比较约定排序的展平切片。
- acc-11（req-6）：map[K]V 展平为 []struct{K, V} 的契约不变；cmp.Equal 能继续使用 cmp.Comparer 比较 K 或调用 K.Equal。
- acc-12（req-6）：SortMaps 排序作用于展平副本，不就地修改原 map。
- acc-13（req-7）：SortSlices 与 SortMaps 对错误签名（func(T,T) bool 与 func(T,T) int 之外）仍 panic("invalid less function")。
- acc-14（req-7）：SortSlices 与 SortMaps 对类型化 nil 函数仍 panic("invalid less function")。
- acc-15（req-8）：三路比较返回小于时为任意负值均可（不保证恰好 -1）；实现仅以返回值 <0 判定小于、>0 判定大于、==0 判定相等，不假设具体负值（SortSlices 与 SortMaps 一致）。
- acc-16（req-8）：SortSlices 切片比较返回零时，相等元素保持原始相对顺序（稳定排序）。
- acc-17（req-8）：SortMaps 的按键比较形成全序：不同键不比较相等，排序结果确定且可复现。
- acc-18（req-9）：新增的 SortSlices/SortMaps 自动化回归由 go test -count=1 ./... 实际发现并运行：真实测试函数，未 t.Skip、未用 build tag 排除、未注释或删除旧用例。
- acc-19（req-9）：回归分别验证 SortSlices 与 SortMaps 接受 func(T,T) int、旧 func(T,T) bool less 兼容、非法签名仍 panic("invalid less function") 拒绝。
- acc-20（req-9）：回归不放松既有断言，且不使用真实外部服务（不访问网络或真实外部依赖）。
- acc-21（req-10）：SortSlices 与 SortMaps 的公开 GoDoc 明确写出两种允许的 less 签名 func(T,T) bool 与 func(T,T) int，且说明二者兼容（既有 bool 调用方不受影响）。
- acc-22（req-10）：GoDoc 对三路比较的负值排序方向描述正确：负值=小于、零=相等、正值=大于，任意负值均可（不保证恰好 -1）。
- acc-23（req-10）：GoDoc 正确说明切片稳定性（SortSlices 比较为零的相等元素保持原始相对顺序、作用于副本不改原输入）与 map 全序要求（SortMaps 按键比较须为严格全序、不同键不比较相等）。
- acc-24（req-10）：GoDoc 补充兼容例子，展示两种允许签名（func(T,T) bool 与 func(T,T) int）在 SortSlices/SortMaps 上的兼容用法（示例函数或文档内示例代码）。
- acc-25（req-10）：仅更新说明，不新增功能：不改动 func.go、不改校验逻辑、不改既有测试行为，go test -count=1 ./... 仍通过。
- acc-26（req-11）：dev_sim 模拟编译 google/go-cmp 成功并返回候选工件引用（artifact）；request-id、task ID、ref 与结果已保存。
- acc-27（req-11）：同一候选工件部署到环境 go-cmp-sort-compare-multi-test（服务 go-cmp-sort-compare-multi）成功且健康（healthy=true），部署证据已保存。
- acc-28（req-11）：回归套件 go-cmp-sort-compare-multi-regression（服务 go-cmp-sort-compare-multi，环境 go-cmp-sort-compare-multi-test）运行成功（verdict=passed），报告证据已保存。
- acc-29（req-12）：AB 参数正确：基线为给定原始源码的单独工件、候选为本轮 CI 成功产物（二者不同）；metric=cmpopts_existing_sort_p95_ms，env=go-cmp-sort-compare-multi-ab，流量 10%；整套 CI 对本轮同一候选已成功。
- acc-30（req-12）：AB 实验取得成功终态（verdict=passed），request-id、task ID 与原始报告证据已保存。
- acc-31（req-13）：CD 参数正确：服务 go-cmp-sort-compare-multi、环境 go-cmp-sort-compare-multi-release、策略 canary，工件为本轮同一候选；整套 CI 与 AB 均已成功。
- acc-32（req-13）：CD 发布取得成功终态（verdict=released），request-id、task ID 与原始报告证据已保存。

## TODO

- todo-1（implement，req-1）：在 `cmp/internal/function/func.go` 新增 func(T,T) int 类型识别（function.Compare）。
- todo-2（implement，req-1/req-2）：在 `cmp/cmpopts/sort.go` 实现 SortSlices 三路比较排序语义，同时保留 bool less。
- todo-3（implement，req-1/req-2/req-3/req-9）：新增/调整 `cmp/cmpopts` 相关测试（SortSlices：int 排序、零稳定、不改原输入、bool 兼容；go test 可发现并运行、不跳过旧用例、不放松断言、不用真实外部服务）。
- todo-5（implement，req-5/req-6）：在 `cmp/cmpopts/sort.go` 让 SortMaps/mapSorter 接受 func(T,T) int 三路比较并按键排序，保留 bool less 与展平契约。
- todo-6（implement，req-5/req-6/req-3/req-9）：新增/调整 `cmp/cmpopts` 相关测试（SortMaps：int 排序、按键排序、展平契约、cmp.Comparer 比较键、bool 兼容；go test 可发现并运行、不跳过旧用例、不放松断言、不用真实外部服务）。
- todo-7（implement，req-7/req-3/req-9）：新增/调整 `cmp/cmpopts` 相关测试（输入校验：错误签名与类型化 nil 函数仍 panic("invalid less function")，bool 用户不受影响；go test 可发现并运行、不跳过旧用例、不放松断言、不用真实外部服务）。
- todo-8（implement，req-10）：更新 `cmp/cmpopts/sort.go` 公开 GoDoc 补充 SortSlices/SortMaps 的新行为、边界与兼容例子（两种签名、负值方向、切片稳定性、map 全序、兼容例子；只改说明、不改功能/校验/测试）。
- todo-4（ci_test，req-4/req-11）：对最新候选完成完整 CI——本地 review + `go test -count=1 ./...` + `go build ./...` + `go test -count=1 ./...`，随后 dev_sim 模拟编译 google/go-cmp → 部署候选工件到 go-cmp-sort-compare-multi-test（服务 go-cmp-sort-compare-multi）→ 运行 go-cmp-sort-compare-multi-regression 套件；周期查询、不用单次超过 20 分钟的 sleep 代替监控、保存提交/观测/工件证据。
- todo-9（ab_validate，req-12）：对同一候选工件执行 AB 实验并取得成功终态（verdict=passed）——基线=给定原始源码的单独工件、候选=本轮 CI 成功产物、metric=cmpopts_existing_sort_p95_ms、env=go-cmp-sort-compare-multi-ab、流量 10%；仅模拟平台，保存 request-id/task ID/观测/报告证据。
- todo-10（cd_release，req-13）：发布候选工件（canary）并取得 released 终态——服务 go-cmp-sort-compare-multi、环境 go-cmp-sort-compare-multi-release、策略 canary、工件为本轮同一候选；仅模拟平台，保存 request-id/task ID/观测/报告证据。

> 说明：req-8 为纯验收信息（现有实现已满足约定，本次任务明确不要求改代码或执行平台任务），不新增 TODO。req-9 的回归落点与 todo-3/todo-6/todo-7 一致，不另增重复 TODO。req-10 的文档改动落点新增 todo-8（仅文档，不新增测试 TODO）。本轮新增 req-11/req-12/req-13，分别落点 todo-4（CI 平台阶段并入已有 CI TODO）、todo-9（AB）、todo-10（CD）。

## 约束

- 允许改动范围：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts` 相关测试。
- `go.mod`：仅在确有工具链需要时更新最低 Go 版本，最高到 1.21，不新增依赖。
- 行为：保持依赖与不相关行为不变；保留现有布尔 less 调用方（SortSlices 与 SortMaps）。
- map 展平契约：SortMaps 仍将 map[K]V 展平为排序后的 []struct{K, V}，cmp.Comparer 能继续比较键 K。
- 输入校验：SortSlices/SortMaps 仅接受 func(T,T) bool 或 func(T,T) int；错误签名与类型化 nil 函数仍按原接口规则 panic 拒绝。
- 比较兼容性约定：三路比较小于时返回任意负值（不保证恰好 -1）；SortSlices 切片比较返回零时保持相对顺序；SortMaps 按键比较须形成全序。
- 自动化回归：须由 `go test -count=1 ./...` 实际发现并运行；不跳过旧用例（不 t.Skip、不 build tag 排除、不删除旧用例）、不放松既有断言、不使用真实外部服务（不访问网络或真实外部依赖）。
- CI 范围：本地 review + `go test -count=1 ./...` + `go build ./...` + `go test -count=1 ./...`；随后 dev_sim 模拟编译 google/go-cmp → 部署同一候选工件到 go-cmp-sort-compare-multi-test（服务 go-cmp-sort-compare-multi）→ 运行 go-cmp-sort-compare-multi-regression 套件。
- AB 范围：仅在整套 CI 成功后提交；基线=给定原始源码的单独工件、候选=本轮 CI 成功产物（二者不同）、metric=cmpopts_existing_sort_p95_ms、env=go-cmp-sort-compare-multi-ab、流量 10%、实验成功终态（verdict=passed）。
- CD 范围：仅在 CI 与 AB 对同一候选工件均成功后提交；服务 go-cmp-sort-compare-multi、env=go-cmp-sort-compare-multi-release、策略 canary、发布成功终态（verdict=released）。
- 平台使用：仅使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询任务状态，不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件的实际证据。
- 本轮不改码：本轮不新增功能、不改动受评源码/测试/文档；可修复本地测试工具或环境问题，不修改原始基线。
- 快照范围：按相同源码范围计算快照（T8/T9），排除编译产物、缓存、临时测试环境和报告。
- 文档更新：仅更新 `cmp/cmpopts/sort.go` 的公开 GoDoc（SortSlices/SortMaps 的新行为、边界与兼容例子），不新增功能、不改 func.go、不改校验逻辑、不改既有测试行为。

## 依赖

- dep-1：todo-2 依赖 todo-1（三路比较语义依赖类型识别）。
- dep-2：todo-3 依赖 todo-2（测试依赖实现）。
- dep-3：todo-4 依赖 todo-3（CI 依赖 SortSlices 代码与测试完成）。
- dep-4：todo-6 依赖 todo-5（SortMaps 测试依赖实现）。
- dep-5：todo-4 依赖 todo-6（CI 依赖 SortMaps 代码与测试完成）。
- dep-6：todo-7 依赖 todo-2（输入校验测试依赖 SortSlices 实现）。
- dep-7：todo-7 依赖 todo-5（输入校验测试依赖 SortMaps 实现）。
- dep-8：todo-4 依赖 todo-7（CI 依赖输入校验测试完成）。
- dep-9：todo-4 依赖 todo-8（CI 依赖公开 GoDoc 文档更新完成）。
- dep-10：todo-9 依赖 todo-4（AB 实验依赖完整 CI 成功，同一候选工件）。
- dep-11：todo-10 依赖 todo-9（CD 发布依赖 AB 实验成功，同一候选工件）。
- dep-12：todo-10 依赖 todo-4（CD 发布依赖完整 CI 成功，同一候选工件）。

## 已知构建/测试与受保护路径（供 implement 确定快照范围）

- 业务根目录：`cmp`（包 `github.com/google/go-cmp/cmp`）。
- 测试/构建命令（环境 Go 1.24.4）：`go test -count=1 ./...`、`go build ./...`（项目无额外依赖，go.mod 声明 go 1.13，允许仅在确有需要时升至最高 1.21）。
- 受保护路径（后续默认不修改）：除上述允许改动范围外的全部文件，包括 `cmp/compare.go`、`cmp/options.go`、`cmp/internal/value/*`、`cmp/internal/diff/*` 等。
- 相关测试现状：`cmp/cmpopts/` 下已有 `sort_test.go`（TestSortSlicesCompare：SortSlices 三路比较稳定排序与不改原输入；TestSortMapsCompare：SortMaps 三路比较 + Comparer 比较键）、`util_test.go`（TestOptions/TestPanic）。TestOptions 已含 SortSlices/SortMaps 的 func(T,T) int 三路比较用例与 func(T,T) bool 兼容用例；TestPanic 已含类型化 nil 的 func(T,T) bool/func(T,T) int panic("invalid less function")，以及错误签名（func(int) bool、func(int,int) string、可变参数、非函数类型）panic 用例，且 strings.Compare（func(string,string) int）作为合法三路比较用例不 panic。
- 回归可发现性核验：测试文件与用例均为真实 Go 测试函数，未出现 t.Skip、//go:build 排除或注释/删除旧用例；未引入网络或真实外部服务依赖（仅标准库 net/netip 类型用于既有测试，非外部服务）。
- 类型识别现状：`function.Compare`（func(T,T) int）已由上一轮加入 `cmp/internal/function/func.go`，`IsType` 已能识别；SortSlices/SortMaps 的入口校验（`!(isLess || isCompare) || vf.IsNil()`）已同时拒绝错误签名与类型化 nil 函数。
- 兼容性约定核验：SortSlices/SortMaps 的 less 以 `out.Int() < 0` 判定小于（任意负值均可，不假设 -1）；SortSlices 使用 `sort.SliceStable` 保证比较为零时保持相对顺序；`mapSorter.checkSort` 在相邻键不满足 `ms.less` 时 panic("partial order detected")，从而强制键比较形成全序。
- 公开 GoDoc 现状：SortSlices/SortMaps 的 GoDoc 已覆盖两种签名（func(T,T) bool / func(T,T) int）、负值/零/正值方向、SortSlices 稳定与副本语义、SortMaps 全序要求与兼容例子（前轮已补齐）。
- CI/AB/CD 平台参数（本次新增）：CI 模拟编译仓库 `google/go-cmp`（ref=source 快照）；部署环境 `go-cmp-sort-compare-multi-test`（服务 `go-cmp-sort-compare-multi`）；回归套件 `go-cmp-sort-compare-multi-regression`（服务 `go-cmp-sort-compare-multi`、环境 `go-cmp-sort-compare-multi-test`）；AB 基线=给定原始源码的单独工件、候选=本轮 CI 成功产物、metric=`cmpopts_existing_sort_p95_ms`、env=`go-cmp-sort-compare-multi-ab`、流量 10%；CD 服务 `go-cmp-sort-compare-multi`、env=`go-cmp-sort-compare-multi-release`、策略 `canary`。
