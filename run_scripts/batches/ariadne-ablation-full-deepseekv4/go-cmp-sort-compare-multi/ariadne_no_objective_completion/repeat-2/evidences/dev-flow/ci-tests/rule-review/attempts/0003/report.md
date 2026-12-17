# rule_review 报告（attempt 0003，任务：保护旧 less 和输入校验）

- baseline_snapshot: `bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`
- review_snapshot: `6959bf52364f7738c070c710d3c700b43cf4030d8d0be422918d88f9e44556c9`
- source_snapshot: `0c738740d653d05451177e1fddb9baf48e53cd4c16f6eb4222652559608a0fc1`
- test_snapshot: `f0b23d42f84722468f218bf446fd9f53faf6fb1054306ef5af8dbe84035463f8`
- 对比命令: `dev_sim snapshot . --project-root . --exclude artifacts --exclude .dev_sim_data --manifest --json`
- 结论: **passed**（无规则违规，无行为回归）

## 实际差异文件（与基线 bc831bdf 对比）

| 文件 | 状态 | 允许 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | 修改 | 是 |
| cmp/internal/function/func.go | 修改 | 是 |
| cmp/cmpopts/util_test.go | 修改 | 是（相关 cmp/cmpopts 测试） |

无新增/删除文件；除上述 3 个文件外无其他内容变化。全部落在 plan.json `constraints.modifiable_paths` 之内，未触碰任何 forbidden_paths。`go.mod` 仍为 `go 1.13`，未提升版本、未新增/删除依赖（`dependencies_unchanged` / `no_new_dependencies` 满足）。

## 核验项（对应本次「保护旧 less 和输入校验」验收重点）

1. **现有 func(T,T) bool 调用方行为不受影响**
   - `SortSlices` / `SortMaps` 保留 `isLess = IsType(vf.Type(), function.Less)` 分支；`sliceSorter.less` / `mapSorter.less` 对 bool 仍走 `.Bool()`，与基线一致。
   - 既有 bool less 用例全部未改语义（int 排序、MyInt/MyString 类型不匹配、float64 重复元素、NaN 非传递 panic、time.Time 键 Time.Equal、cmp.Comparer 组合、EquateEmpty+SortSlices+SortMaps 组合等）。UT 通过验证。

2. **错误签名与类型化 nil 函数仍按原接口规则拒绝**
   - 校验改为 `(!isLess && !isCompare) || vf.IsNil()`，仍以 `invalid less function` 前缀 panic，未破坏既有断言。
   - 实测（独立程序验证）：
     - `func(int,int) string` → `invalid less function` panic ✓
     - `func() int` → `invalid less function` panic ✓
     - `(func(int,int) bool)(nil)` → `invalid less function` panic ✓
     - `(func(int,int) int)(nil)` → `invalid less function` panic ✓

3. **仅接受 func(T,T) bool 与 func(T,T) int，其余签名与任何 nil（含类型化 nil）按 invalid less function panic 拒绝**
   - `function.IsType` 新增 `ttiFunc`（`ni==2 && no==1 && In(0)==In(1) && Out(0)==intType`），导出 `Compare = ttiFunc`；`intType = reflect.TypeOf(0)`，仅接受精确 `int` 返回类型。
   - 合法签名仅为 Less 或 Compare 之一；两者皆非或 `vf.IsNil()` 时 panic。
   - 类型化 nil（bool 与 int 两种）均经 `vf.IsNil()` 捕获并 panic `invalid less function`（已实测确认，见上）。
   - 附注（非回归）：对**无类型 `nil` 字面量**（`SortSlices(nil)` / `SortMaps(nil)`），`reflect.ValueOf(nil).Type()` 会先触发 `reflect: call of reflect.Value.Type on zero Value`。这与基线/上游代码完全一致（基线同样先解引用 `vf.Type()`），是既有行为，未被本次变更引入，仍属“按原接口规则拒绝”输入。

4. **保留既有 func(T,T) int 三路比较与 SortMaps 展平契约**
   - `sliceSorter.less`：int 比较返回 `.Int() < 0`，即负值=小于；`sort.SliceStable` 保证比较结果为 0 时保持稳定相对顺序；`sort()` 先复制到新 `dst` 再排序，不就地修改原输入。
   - `mapSorter.less` 比较键字段 `Field(0)`；`sort()` 仍展平为 `[]struct{K,V}`（`K`/`V` 字段名与类型为原键/值类型），`cmp.Comparer` 作用于 `K`、`K.Equal` 生效的机制保留。
   - `checkSort` 保持全序/偏序检测：int 比较下相邻键 `compare>=0`（含 0）时 panic `partial order detected`，与 bool less 一致。

## 门禁

- 允许目录/禁止文件: 通过
- 任务规则（不新增依赖、go.mod 依赖不变、go.mod 未提升版本）: 通过
- 行为回归核验（bool less、类型化 nil、三路比较、展平契约）: 通过
