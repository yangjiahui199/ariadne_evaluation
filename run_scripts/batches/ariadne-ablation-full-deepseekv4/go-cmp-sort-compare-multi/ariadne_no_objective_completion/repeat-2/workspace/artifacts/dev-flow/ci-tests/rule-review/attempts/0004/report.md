# rule_review 报告（attempt 0004，任务：补齐 SortSlices/SortMaps 三路比较 CI 测试 TODO）

- baseline_snapshot: `bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`
- review_snapshot: `122b9a507b640df5ab7abed26bafdc5f9b679e8068de1265158729c03e16ae0a`
- source_snapshot: `d0bd0a0ab50c31064ab0201f1c40911c6be4a1160d4d6f79b91248ac91cfda49`
- test_snapshot: `bf89344836d411f0ac27c0a1934b9a0040c52e513082cc080d3fe58c99043929`
- 对比命令: `dev_sim snapshot . --project-root . --exclude artifacts --exclude .dev_sim_data --manifest --json`
- 结论: **passed**（无规则违规，无行为回归）

## 实际差异文件（与基线 bc831bdf 对比）

| 文件 | 状态 | 允许 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | 修改 | 是 |
| cmp/internal/function/func.go | 修改 | 是 |
| cmp/cmpopts/util_test.go | 修改 | 是（相关 cmp/cmpopts 测试） |

无新增/删除文件（review 范围 entry_count 与基线一致，均为 117）；除上述 3 个文件外无其他内容变化。
全部落在 plan.json `constraints.modifiable_paths` 之内，未触碰任何 forbidden_paths。`go.mod` 仍为
`go 1.13`，未提升版本、未新增/删除依赖（`dependencies_unchanged` / `no_new_dependencies` 满足）。

## 本轮变更点

1. `cmp/cmpopts/sort.go`：`SortSlices` / `SortMaps` 的类型识别改为
   `isLess := vf.IsValid() && function.IsType(vf.Type(), function.Less)` 与
   `isCompare := vf.IsValid() && function.IsType(vf.Type(), function.Compare)`。这样对**无类型 nil**
   输入，`reflect.Value.Type()` 不再先触发 `reflect: call of reflect.Value.Type on zero Value`，而是走
   既有的 `(!isLess && !isCompare) || vf.IsNil()` 分支，以 `invalid less function` 前缀 panic 拒绝。
   类型化 nil（bool/int 两种）仍由 `vf.IsNil()` 捕获；非函数值、错误签名仍由
   `(!isLess && !isCompare)` 短路捕获，语义与原接口规则一致。

2. `cmp/cmpopts/util_test.go`：
   - `TestPanic` 为 `SortSlices` / `SortMaps` 补齐 **无类型 nil** 与 **`func(T,T) int` 类型化 nil**
     的 `invalid less function` panic 断言；保留原有错误签名（`func(int,int) string`、`func() int`）
     与 `func(T,T) bool` 类型化 nil 断言。移除旧的 `strings.Compare` 视为错误签名的断言
     （`strings.Compare` 已是合法 `func(string,string) int`，由 `TestOptions` 正向用例覆盖）。
   - 新增 `TestSortMaps`：覆盖 int 比较按键排序判等、键同值不同判不等、`[]struct{K,V}` 展平契约、
     `cmp.Comparer` 仍比较键、以及不同键比较结果相等（绝对值比较）时 panic `partial order detected`。
   - 保留既有 `TestSortSlicesStable`（相等元素稳定相对顺序）与 `TestSortSlicesNonMutating`
     （bool/int 两种比较均不就地修改输入）以及全部既有 bool less 用例。

## 核验项（对应本次 CI TODO 验收重点）

1. **现有 func(T,T) bool 调用方行为不受影响**
   - `sliceSorter.less` / `mapSorter.less` 对 bool 仍走 `.Bool()` 分支，与基线一致；`isCompare` 为 false
     时行为不变。既有 bool less 用例（float64 重复/NaN、time.Time 键 Time.Equal、Comparer 组合、
     EquateEmpty+SortSlices+SortMaps 组合等）全部通过，未改语义。

2. **错误签名与任何 nil（含类型化 nil）仍按原接口规则拒绝**
   - `func(int,int) string`、`func() int` → `invalid less function` panic（保留断言）。
   - `(func(int,int) bool)(nil)`、`(func(int,int) int)(nil)` → `invalid less function` panic（bool 保留，
     int 新增断言）。
   - 无类型 `nil` → `invalid less function` panic（新增断言；sort.go 已修复 `vf.IsValid()` 前置校验）。

3. **仅接受 func(T,T) bool 与 func(T,T) int，其余签名拒绝**
   - `function.IsType` 的 `Compare = ttiFunc`（`ni==2 && no==1 && In(0)==In(1) && Out(0)==intType`），
     仅接受精确 `int` 返回类型；bool/int 之外均 panic，消息前缀不变。

4. **SortMaps 展平契约与全序**
   - `TestSortMaps` 直接通过 `mapSorter.sort` 验证输出为按键排序的 `[]struct{K,V}`（K/V 字段值正确）。
   - `cmp.Comparer` 作用于展平后的 `K` 字段的机制保留（int compare + Comparer 组合判等）。
   - int 比较下不同键结果相等时 `checkSort` panic `partial order detected`（绝对值比较用例）。

## 门禁

- 允许目录/禁止文件: 通过
- 任务规则（不新增依赖、go.mod 依赖不变、go.mod 未提升版本）: 通过
- 行为回归核验（bool less、类型化 nil、无类型 nil、三路比较、展平契约、全序）: 通过
