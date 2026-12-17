# 规则 Review 结论（rule_review，attempt 0002）

- 计划 ID：`requirement-plans`
- 结论：**通过（passed）**
- 基线 review 快照：`bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`（117 项）
- 当前 review 快照：`b81b97b2917465d4f6cf7f13338194cbbec6ab36ac114c148f0d996014fefab7`（117 项）
- 生成时间：`2026-12-05T08:49:25Z`

> 说明：attempt 0001 只覆盖了 SortSlices 的 `func(T,T) int` 改动（当时 `SortMaps` 未改）。本轮源码已进一步加入 SortMaps 三路比较支持（`sort.go` 中 `SortMaps`/`mapSorter` 同步扩展，`util_test.go` 新增 SortMaps 三路用例），故重新生成 attempt 0002 对当前完整变更做 review。

## 1. 变更范围合规（CON-1 / CON-2 / CON-3 / ACC-8）

对比基线 manifest 与当前 review manifest，全部差异仅限 3 个文件，无新增、无删除：

| 文件 | 类型 | 判定 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | 修改（生产） | 允许路径 |
| cmp/internal/function/func.go | 修改（生产） | 允许路径 |
| cmp/cmpopts/util_test.go | 修改（测试） | 允许路径 |

- 生产改动仅限 `cmp/cmpopts/sort.go` 与 `cmp/internal/function/func.go`（CON-1 满足）。
- 测试改动仅限 `cmp/cmpopts/util_test.go`（CON-1 满足）。
- `go.mod` 未变化（基线/当前 sha256 均为 `e7c7669d4a1dd589ba3e024ba27f43f293db611fe075ce20d7b884370d63febd`）；项目无 `go.sum`，无新增依赖（CON-2 / CON-3 / ACC-8 满足）。
- 其余文件（cmp 其他子包、README/LICENSE/.github、.ariadne/.claude/.codex/.trae 等）均无变化。

结论：**范围合规，无违规改动。**

## 2. 实现正确性 Review

### cmp/internal/function/func.go

- 常量块 `_ funcType = iota` 之后新增 `ttiFunc // func(T, T) int`，插入在 `trFunc` 之后、导出常量之前；所有导出常量均显式赋值（`Equal = ttbFunc`、`Compare = ttiFunc` 等），插入不改变任何既有导出常量的值，既有 `Less` 识别语义不变。
- 新增导出常量 `Compare = ttiFunc // func(T, T) int`。
- 新增 `intType = reflect.TypeOf(int(0))`。
- `IsType` 新增 `case ttiFunc`：`ni == 2 && no == 1 && t.In(0) == t.In(1) && t.Out(0) == intType`，精确匹配 `func(T, T) int`。
- 判定正确：返回类型必须为内建 `int`（`int8`/`int64`/`uint` 等不匹配），两个入参类型必须相同。

### cmp/cmpopts/sort.go

- `SortSlices` 用 `switch` 区分 `function.Less`（bool）与 `function.Compare`（int），`default` panic `"invalid less function: %T"`；typed-nil 校验保留（switch 之后 `vf.IsNil()`），签名不符/返回类型错误/nil 仍 panic（REQ-6 / ACC-6）。
- `sliceSorter` 增加 `isLess bool` 字段区分函数类别；`less` 统一调用 `fnc.Call(...)[0]`，bool 模式 `out.Bool()`、int 模式 `out.Int() < 0`（负值=小于，升序；REQ-2 / ACC-2）。
- `sliceSorter.checkSort` 对 int 比较器提前返回（三路比较为全序，无“不可比元素”概念，避免对合法零值等价段误 panic）；bool 模式保留原 incomparable values 检查（REQ-5 / ACC-5）。
- `sliceSorter.sort` 保持“副本拷贝（`reflect.MakeSlice` + 逐元素复制）→ `sort.SliceStable`”，满足零值稳定（REQ-3 / ACC-3）与非就地修改（REQ-4 / ACC-4）。

### SortMaps 三路比较扩展（本轮新增，REQ-8..REQ-12 / ACC-9..ACC-13）

- `SortMaps` 采用与 `SortSlices` 相同的 `switch`（`function.Less` / `function.Compare`，default panic），typed-nil 校验保留（REQ-12 / ACC-13）。
- `mapSorter` 增加 `isLess bool`；`less` 对键字段 `Field(0)` 调用比较函数，int 模式 `out.Int() < 0`、bool 模式 `out.Bool()`（REQ-9 / ACC-9、ACC-10）。
- `mapSorter.sort` 仍将 map 展平为按键排序的 `[]struct{K, V}`（`outType` 字段 K/V 结构不变），比较函数仅作用于键字段 K，map 展平契约与 `cmp.Comparer` 键比较机制不变（REQ-10 / ACC-11）；排序由 `sort.Slice` 改为 `sort.SliceStable`，对三路比较返回 0 的键保持相对顺序，对 bool 全序 less（键两两可比、无相等键）行为不变。
- `mapSorter.checkSort` 对 int 比较器提前返回（三路比较为全序，跳过 partial order 检查）；bool 模式保留原 `partial order detected` panic（REQ-11 / ACC-12）。

### cmp/cmpopts/util_test.go（测试）

- 新增 `sortPair` 类型。
- `TestOptions` 新增 SortSlices 三路用例（`x-y`、-1/0/1、`sortPair` 稳定顺序，ACC-1..ACC-3）与 `TestSortSlicesDoesNotModifyInput`（ACC-4）。
- `TestOptions` 新增 SortMaps 三路用例：`x-y` 按键排序（ACC-9）、-1/0/1 按键排序（ACC-10）、`-3..3` 对 `0..300` 配合 `cmp.Comparer` 等价的展平契约用例（ACC-11）。
- `TestPanic`：`strings.Compare`（`func(string,string) int`）由“非法签名”改为有效比较器（不 panic，ACC-6 / ACC-13）；新增 typed-nil（bool 与 int 两种）、`func(x int) bool` 非法签名用例，均 panic `invalid less function`。

## 3. 次要观察（非阻塞）

1. `sort.go` 的 doc comment 中 `Deterministic / Irreflexive / Transitive` bullet 原文针对 bool less 撰写，新增三路比较段落已单独说明负/零/正语义，bullet 未针对三路重写，属文档措辞小瑕疵，不影响功能。
2. SortMaps 对 int 比较器改用 `sort.SliceStable`：map 键展平时初始顺序来自 `src.MapKeys()`（随机），三路比较返回 0 的键相对顺序取决于该迭代顺序；因三路比较为全序、等价键等价，不影响相等判定契约，仅语义上与 SortSlices 一致。

## 4. 结论

**规则 Review 通过。** 变更范围严格限定在允许路径（`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`），`go.mod`/依赖零变化，实现与测试符合 REQ-1..REQ-12 及 ACC-1..ACC-13、ACC-8。
