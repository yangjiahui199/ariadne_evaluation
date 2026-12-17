# 规则 Review 结论（rule_review）

- 计划 ID：`requirement-plans`
- 结论：**通过（passed）**
- 基线 review 快照：`bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`（117 项）
- 当前 review 快照：`7ee7e0e5ae236edf4ccffd76aa8e7bd1d863b6e2715952078a0a45a88f72610c`（117 项）
- 生成时间：`2026-12-05T08:08:09Z`

## 1. 变更范围合规（CON-1 / CON-2 / CON-3 / ACC-8）

对比基线 manifest 与当前 review manifest，全部差异仅限 3 个文件，无新增、无删除：

| 文件 | 类型 | 判定 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | 修改（生产） | 允许路径 |
| cmp/internal/function/func.go | 修改（生产） | 允许路径 |
| cmp/cmpopts/util_test.go | 修改（测试） | 允许路径 |

- 生产改动仅限 `cmp/cmpopts/sort.go` 与 `cmp/internal/function/func.go`（CON-1 满足）。
- 测试改动仅限 `cmp/cmpopts/util_test.go`（CON-1 满足）。
- `go.mod` 未变化（基线/当前 sha256 均为 `e7c7669d4a1dd589ba3e024ba27f43f293db611fe075ce20d7b884370d63febd`，未出现在差异清单中）；项目无 `go.sum`，无新增依赖，依赖零变化（CON-2 / CON-3 / ACC-8 满足）。
- 其余文件（cmp 包、internal 其他子包、README/LICENSE/.github 等）均无变化。

结论：**范围合规，无违规改动。**

## 2. 实现正确性 Review

### cmp/internal/function/func.go

- 新增 `ttiFunc // func(T, T) int` 常量，插在 `trFunc` 之后；后续导出常量均显式赋值（`Equal = ttbFunc` 等），既有导出常量的值不受影响，既有 `Less` 识别语义不变。
- 新增导出常量 `Compare = ttiFunc // func(T, T) int`。
- 新增 `intType = reflect.TypeOf(int(0))`。
- `IsType` 新增 `case ttiFunc`：`ni == 2 && no == 1 && t.In(0) == t.In(1) && t.Out(0) == intType`，精确匹配 `func(T, T) int`。
- 判定正确：返回类型必须是内建 `int`（`int8`/`int64`/`uint` 等不匹配），两个入参类型必须相同。

### cmp/cmpopts/sort.go

- `SortSlices` 用 `switch` 区分 `function.Less`（bool）与 `function.Compare`（int），`default` panic `"invalid less function: %T"`；typed-nil 校验保留（switch 后 `vf.IsNil()`），签名不符/返回类型错误/nil 仍 panic（REQ-6 / ACC-6）。
- `sliceSorter` 增加 `isLess bool` 字段区分函数类别（`fnc` 注释同步更新）。
- `less` 统一调用 `fnc.Call(...)[0]`：bool 模式 `out.Bool()`，int 模式 `out.Int() < 0`（负值=小于，升序；REQ-2 / ACC-2）。
- `checkSort` 对 int 比较器提前返回（三路比较为全序，无“不可比元素”概念，避免对合法零值等价段误 panic）；bool 模式保留原 incomparable values 检查，既有 NaN panic 行为不变（REQ-5 / ACC-5）。
- `sort` 方法保持“副本拷贝（`reflect.MakeSlice` + 逐元素复制）→ `sort.SliceStable`”逻辑，满足零值稳定（REQ-3 / ACC-3）与非就地修改（REQ-4 / ACC-4）。
- `SortMaps` 未改动，仍只接受 `func(T,T) bool`；`mapSorter` 未受影响。

### cmp/cmpopts/util_test.go（测试）

- 新增 `sortPair` 类型。
- `TestOptions` 新增 3 个用例：`func(int,int) int { return x-y }` 排序（ACC-1）、-1/0/1 三路比较（ACC-2）、`sortPair` 稳定顺序（相同 Key 保持 Val 相对顺序，ACC-3）。
- `TestPanic`：原 `strings.Compare` 用例（`func(string,string) int`）由“非法签名”改为有效比较器（不 panic，ACC-6）；新增 `(func(_, _ int) bool)(nil)` 与 `(func(_, _ string) int)(nil)` 两个 typed-nil 用例、以及 `func(x int) bool` 非法签名用例，均 panic `invalid less function`（ACC-6）。
- 新增 `TestSortSlicesDoesNotModifyInput`：三路比较排序后原输入切片保持不变（ACC-4）。

## 3. 次要观察（非阻塞）

1. `sort.go` 的 doc comment 中 `Deterministic / Irreflexive / Transitive` 三个 bullet 原文针对 bool less 撰写；新增的三路比较段落已单独说明三路语义（负/零/正），bullet 未针对三路重写，属文档措辞小瑕疵，不影响功能。
2. `checkSort` 的相等序列判定 `start = i` 逻辑为既有上游行为，本次对 bool 模式未改动该逻辑；int 模式通过提前返回跳过检查，语义正确。

## 4. 结论

**规则 Review 通过。** 变更范围严格限定在允许路径（`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`），`go.mod`/依赖零变化，实现与测试符合 REQ-1..REQ-6 及 ACC-1..ACC-6、ACC-8。
