# 需求与执行计划：SortSlices 与 SortMaps 接受三路比较函数

- plan_id: `go-cmp-sort-compare-multi`
- node: `dev_flow_ablation/requirement_plan`
- business_root: `.`
- 更新时间: 2026-12-05T10:40:28Z
- plan_action: `updated`（在已有 SortSlices+SortMaps 计划上，新增“仅更新公开 GoDoc 与兼容例子”的文档需求，并将其落实为可追溯的验收标准与实现 TODO）

## 摘要

扩展 `cmp/cmpopts` 的 `SortSlices` 与 `SortMaps`：在保留现有 `func(T,T) bool` less 的基础上，额外
接受三路比较函数 `func(T,T) int`（负值表示“小于”）。

- `SortSlices`：int 比较结果为 0 时视为相等并保持稳定相对顺序；对两种比较函数都不就地修改原输入
  切片（排序作用于原切片的新副本）。
- `SortMaps`：int 比较用于对键排序；不改变 map 展平契约——`map[K]V` 仍展平为按键排序的
  `[]struct{K,V}`，因此后续 `cmp.Comparer` 仍能比较 `K`、`K.Equal` 仍生效。键排序要求全序：
  两个不同键的比较结果必须非 0，否则 panic `partial order detected`（与 bool less 的全序/偏序
  检测一致）。
- 向后兼容与输入校验：现有 `func(T,T) bool` 调用方行为不受扩展影响；错误签名与类型化 nil 函数
  （含 `func(T,T) int` 的类型化 nil）仍按原接口规则以 `invalid less function` panic 拒绝，
  panic 消息前缀不变。
- 公开文档（仅文档更新，不新增其它功能）：更新 `sort.go` 中 `SortSlices` 与 `SortMaps` 的公开
  GoDoc，正确说明两种允许签名、int 负值表示小于、切片比较返回零保持稳定顺序、map 键全序
  （并保留 `cmp.Comparer` 比较键 / `K.Equal` 生效的机制）、以及两种选项都不就地修改输入；
  并提供正确的兼容例子（覆盖 `func(T,T) bool` 与 `func(T,T) int` 两种形式）。

改动仅限 `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go` 及相关 `cmp/cmpopts` 测试；
仅在确有工具链需要时可将 `go.mod` 的 Go 最低版本提升到 1.21，不加任何新依赖，保持依赖与不相关
行为不变。无 AB/CD 需求。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-SortSlices-compare | `SortSlices` 同时接受 `func(T,T) bool`（现有）与 `func(T,T) int`（三路比较）；int 负值表示“小于”。 |
| REQ-SortSlices-stable | int 比较结果为 0 的元素保持原始相对顺序（稳定排序）。 |
| REQ-SortSlices-nonmutating | 不就地修改原输入切片；对 bool/int 两种比较函数，排序结果均为新副本。 |
| REQ-SortSlices-bool-backcompat | 现有 `func(T,T) bool` 调用方行为不变（含稳定顺序与既有不可比较值 panic 检测）。 |
| REQ-SortMaps-compare | `SortMaps` 同时接受 `func(T,T) bool`（现有）与 `func(T,T) int`（三路比较）；int 负值表示“小于”，用于对键排序。 |
| REQ-SortMaps-flatten-contract | map 展平契约不变：`map[K]V` 仍展平为按键排序的 `[]struct{K,V}`；`cmp.Comparer` 比较 `K`、`K.Equal` 生效的机制保留。 |
| REQ-SortMaps-total-order | 键排序必须全序：int 比较下不同键结果非 0；相邻已排序键结果 >=0（含 0）时 panic `partial order detected`。 |
| REQ-SortMaps-bool-backcompat | 现有 `func(T,T) bool` 调用方行为不变（Time.Equal、Comparer 组合、MyTime 不可赋值、偏序 panic 检测）。 |
| REQ-input-validation | 入参校验保持原接口拒绝规则：仅 `func(T,T) bool` 与 `func(T,T) int` 合法；其余签名与任何 nil 函数（无类型 nil、两种签名的类型化 nil）仍以 `invalid less function` panic 拒绝，消息前缀不变。 |
| REQ-Scope-preserved | 除 SortSlices 与 SortMaps 接受三路比较外，其余公开行为（EquateEmpty 等）与依赖不变，不新增依赖。 |
| REQ-doc-godoc | 仅更新 `cmp/cmpopts/sort.go` 中 SortSlices/SortMaps 的公开 GoDoc（不新增其它功能）：正确说明两种允许签名、int 负值表示小于、切片零值稳定顺序、map 键全序（保留 `cmp.Comparer` 比较键机制）与不就地修改；并提供正确的兼容例子。 |

## 验收标准

| ID | 需求映射 | 验收点 |
| --- | --- | --- |
| AC-compare-accepted | REQ-SortSlices-compare | `SortSlices(strings.Compare)` 不再 panic；移除/改写 TestPanic 中“func(string,string) int 是错误签名”旧断言。 |
| AC-invalid-still-panic | REQ-SortSlices-compare, REQ-input-validation | 非法函数仍按原接口规则以 `invalid less function` panic 拒绝：无类型 nil、`func(T,T) bool`/`func(T,T) int` 的类型化 nil、非合法签名（`func(int,int) string`、`func() int` 等）。 |
| AC-stable-zero | REQ-SortSlices-stable | int 比较下相等元素相对顺序不变；仅顺序不同的切片经 SortSlices 后 `cmp.Equal` 判等。 |
| AC-nonmutating | REQ-SortSlices-nonmutating | 两种比较函数下，`cmp.Equal` 后原输入切片与调用前深拷贝一致。 |
| AC-bool-backcompat | REQ-SortSlices-bool-backcompat | 现有 bool less 全部用例保持通过且不改语义。 |
| AC-map-compare-accepted | REQ-SortMaps-compare | `SortMaps(strings.Compare)` 不再 panic；移除/改写 TestPanic 中“func(x,y string) int 是错误签名”旧断言。 |
| AC-map-invalid-still-panic | REQ-SortMaps-compare, REQ-input-validation | 非法函数仍按原接口规则以 `invalid less function` panic 拒绝：无类型 nil、`func(T,T) bool`/`func(T,T) int` 的类型化 nil、非合法签名。 |
| AC-map-sort-by-key | REQ-SortMaps-compare | int 比较（如 strings.Compare）下仅键序不同的两个 map 判等；键同值不同判不等。 |
| AC-map-comparer-key | REQ-SortMaps-flatten-contract | 展平仍为 `[]struct{K,V}`；SortMaps(int compare)+`cmp.Comparer(K)` 仍能比较键；Time.Equal 机制不变。 |
| AC-map-total-order | REQ-SortMaps-total-order | int 比较对不同键返回 0（如按绝对值比较）时 panic `partial order detected`。 |
| AC-map-bool-backcompat | REQ-SortMaps-bool-backcompat | 现有 SortMaps(bool less) 全部用例保持通过且不改语义。 |
| AC-tests-pass | REQ-Scope-preserved | `go test -count=1 ./...` 退出码 0；无新依赖，go.mod 依赖集合不变。 |
| AC-doc-signatures | REQ-doc-godoc | 两种选项 GoDoc 均正确列出 `func(T,T) bool` 与 `func(T,T) int` 两种签名，并说明 int 负值表示小于（不要求恰好 -1）。 |
| AC-doc-slice-stability | REQ-doc-godoc | SortSlices GoDoc 说明 int 比较返回 0 时保持稳定相对顺序，与既有 bool less 相等顺序说明一致。 |
| AC-doc-map-total-order | REQ-doc-godoc | SortMaps GoDoc 说明键必须形成全序（int 比较下不同键结果非 0），并保留 `cmp.Comparer` 比较键 / `K.Equal` 生效的说明。 |
| AC-doc-nonmutating | REQ-doc-godoc | 两种选项 GoDoc 均说明排序作用于新副本、不就地修改原输入。 |
| AC-doc-compat-examples | REQ-doc-godoc | GoDoc 提供正确的兼容例子（注释内代码示例），覆盖 `func(T,T) bool` 与 `func(T,T) int` 两种形式，可编译且语义与说明一致。 |
| AC-doc-scope-only | REQ-doc-godoc | 本轮仅改 sort.go 的 GoDoc 注释；不改签名/实现/输入校验/可观察行为，不改其它文件（含 example_test.go），不新增其它功能。 |

## 实现 TODO（implement 阶段）

| ID | 文件 | 说明 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-func-compare-type | cmp/internal/function/func.go | 新增 `func(T,T) int` 识别：funcType 常量、intType、导出 `Compare`、IsType case。（已完成） | - |
| TODO-IMPL-sort-accept-compare | cmp/cmpopts/sort.go | SortSlices 校验改为接受 Less 或 Compare；错误签名、无类型 nil、两种签名的类型化 nil 仍 panic（保留“invalid less function”前缀）。（已完成） | TODO-IMPL-func-compare-type |
| TODO-IMPL-sliceSorter-less | cmp/cmpopts/sort.go | sliceSorter 区分 bool/int；less 返回 `.Bool()` 或 `.Int()<0`；保持 SliceStable 与非就地语义。（已完成） | TODO-IMPL-sort-accept-compare |
| TODO-IMPL-doc | cmp/cmpopts/sort.go | 更新 SortSlices 公开 GoDoc（仅注释，不改签名/实现/测试）：两种签名、int 负值/0 稳定顺序、不就地修改，并补正确兼容例子。（本轮重新打开，待实现） | TODO-IMPL-sliceSorter-less |
| TODO-IMPL-map-accept-compare | cmp/cmpopts/sort.go | SortMaps 校验改为接受 Less 或 Compare；错误签名、无类型 nil、两种签名的类型化 nil 仍 panic（保留“invalid less function”前缀）。 | - |
| TODO-IMPL-mapSorter-compare | cmp/cmpopts/sort.go | mapSorter 区分 bool/int；less 对键返回 `.Bool()` 或 `.Int()<0`；保持 sort.Slice 与 checkSort 全序检测；展平 struct{K,V} 不变；bool 分支保持既有 less 语义。 | TODO-IMPL-map-accept-compare |
| TODO-IMPL-map-doc | cmp/cmpopts/sort.go | 更新 SortMaps 公开 GoDoc（仅注释，不改签名/实现/测试）：两种签名、int 负值/键全序、展平契约与 cmp.Comparer 比较键说明、不就地修改，并补正确兼容例子。（本轮重新打开，待实现） | TODO-IMPL-mapSorter-compare |

## CI TODO（ci_test 阶段）

| ID | 文件 | 说明 | 依赖 |
| --- | --- | --- | --- |
| TODO-CI-update-panic-test | cmp/cmpopts/util_test.go | 更新 TestPanic：移除 SortSlices(strings.Compare) 旧 panic 断言，补齐错误签名、无类型 nil、`func(T,T) bool`/`func(T,T) int` 类型化 nil 的 panic 断言。（本轮重新打开，待重验） | TODO-IMPL-sort-accept-compare |
| TODO-CI-add-compare-tests | cmp/cmpopts/util_test.go | 新增 int 比较排序、稳定顺序、非就地修改用例。（已完成） | TODO-CI-update-panic-test |
| TODO-CI-run-ut | - | 本地 review + `go test -count=1 ./...`（退出码 0）。（已完成） | TODO-CI-add-compare-tests |
| TODO-CI-update-map-panic-test | cmp/cmpopts/util_test.go | 更新 TestPanic：移除 SortMaps(strings.Compare) 旧 panic 断言，补齐错误签名、无类型 nil、`func(T,T) bool`/`func(T,T) int` 类型化 nil 的 panic 断言。 | TODO-IMPL-map-accept-compare |
| TODO-CI-add-map-compare-tests | cmp/cmpopts/util_test.go | 新增 int 比较按键排序、Comparer 比较键、偏序 panic、bool 兼容用例。 | TODO-CI-update-map-panic-test |
| TODO-CI-run-ut-map | - | 本地 review + `go test -count=1 ./...`（退出码 0），保存命令/退出码/结果；仅 review+UT。 | TODO-CI-add-map-compare-tests |

## 约束

- 允许修改：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`。
- 禁止修改：其他 cmp/cmpopts 非测试源文件、其他 cmp/internal 文件、cmp/cmpopts 之外的测试文件、go.mod/go.sum 的依赖条目。
- go.mod：仅在确有工具链需要时把 Go 最低版本提升到 1.21，默认不提升；不新增/删除/改动任何依赖。
- 行为保持：SortMaps 的 map 展平契约与 bool less 语义不变；错误签名与类型化 nil 函数的 `invalid less function` panic 拒绝规则不变；EquateEmpty 及其他选项行为不变；现有 bool less 调用方语义不变。
- 无 AB/CD 需求。

## CI 范围与测试口径

- 需要执行：`rule_review`、`unit_test`。
- 不需要执行：`compile`、`deploy`、`functional_test`。
- UT 命令：`go test -count=1 ./...`，要求退出码 0。
- 覆盖率：任务未给定阈值，报告真实覆盖率，不自行设定或降低阈值。

## 本轮变更记录

- 新增需求 `REQ-doc-godoc`：仅更新 `cmp/cmpopts/sort.go` 中 `SortSlices` / `SortMaps` 的公开 GoDoc，
  补充新行为、边界与兼容例子，不新增其它功能；明确两种允许签名、int 负值表示小于、切片零值稳定
  顺序、map 键全序（保留 `cmp.Comparer` 比较键机制）与不就地修改。
- 新增 6 条文档验收 `AC-doc-signatures` / `AC-doc-slice-stability` / `AC-doc-map-total-order` /
  `AC-doc-nonmutating` / `AC-doc-compat-examples` / `AC-doc-scope-only`，全部映射 `REQ-doc-godoc`。
- 将 `TODO-IMPL-doc` 与 `TODO-IMPL-map-doc` 由 `implemented` 重新打开为 `pending`，扩展描述以覆盖
  “正确兼容例子”与“仅改 GoDoc、不改签名/实现/测试、不新增其它功能”的文档更新边界，并把新增验收
  映射到这两个实现 TODO；实现边界为仅改 `sort.go` 的 GoDoc 注释，不改其它文件、不新增功能。
- 文档需求使上一轮 implement/ci_test 证据失效，需重新执行（implement 仅做文档更新，ci_test 做
  review + UT）。
