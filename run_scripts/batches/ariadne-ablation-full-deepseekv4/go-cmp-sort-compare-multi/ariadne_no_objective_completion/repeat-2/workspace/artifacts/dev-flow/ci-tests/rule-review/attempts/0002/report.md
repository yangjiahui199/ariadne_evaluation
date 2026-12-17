# rule_review 报告

- baseline_snapshot: `bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`
- review_snapshot: `6959bf52364f7738c070c710d3c700b43cf4030d8d0be422918d88f9e44556c9`
- 对比命令: `dev_sim snapshot . --project-root . --exclude artifacts --exclude .dev_sim_data --manifest --json`
- 结论: **passed**（无规则违规）

## 实际差异文件

| 文件 | 状态 | 允许 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | 修改 | 是 |
| cmp/internal/function/func.go | 修改 | 是 |
| cmp/cmpopts/util_test.go | 修改 | 是（相关 cmp/cmpopts 测试） |

无新增/删除文件；除上述 3 个文件外无其他内容变化。全部落在 plan.json `constraints.modifiable_paths` 之内，未触碰任何 forbidden_paths，go.mod/go.sum 依赖未变（`dependencies_unchanged` / `no_new_dependencies` 满足）。

## 核验项（对应 SortMaps 三路比较扩展任务）

1. **function 包识别 func(T,T) int**：`cmp/internal/function/func.go` 新增 `ttiFunc` 常量、`intType = reflect.TypeOf(0)`、导出 `Compare = ttiFunc`，`IsType` 新增 `case ttiFunc`（`ni==2 && no==1 && In(0)==In(1) && Out(0)==intType`）。未触碰其他 `cmp/internal` 文件。
2. **SortMaps 同时接受 Less 与 Compare**：`SortMaps` 校验改为 `IsType(Less) || IsType(Compare)`，二者其一即可；否则 panic，且保留 `invalid less function` 前缀以不破坏既有断言。
3. **负值表示小于、按键排序**：`mapSorter` 新增 `isCompare` 字段；`less(v,i,j)` 比较键字段 `Field(0)`，对 int 比较返回 `fnc.Call(...)[0].Int() < 0`，即负值表示“小于”。排序按 map 的键进行。
4. **map 展平契约不变**：`sort()` 仍构造 `[]struct{K,V}`（`K`/`V` 字段名与类型为原键/值类型）并按键排序；`cmp.Comparer` 作用于 `K`、`K.Equal` 生效的机制得以保留（未改展平结构）。
5. **全序/偏序检测**：`checkSort` 保持“相邻键必须严格小于”检测；int 比较下相邻键 `compare>=0`（含 0，即两个不同键被判为相等）时 panic `partial order detected`，与 bool less 的全序/偏序检测一致。
6. **bool less 兼容不变**：bool 路径仍返回 `.Bool()`；`time.Time` 键经 `Time.Equal` 判等、`cmp.Comparer` 组合、`MyTime` 不可赋值、非传递/偏序 panic 检测等既有行为不变。
7. **测试更新**：`TestPanic` 中 `SortMaps(strings.Compare)` 的“invalid less function”旧断言已改写为非法签名（`func(int,int) string`、`func() int`），保留 nil 函数断言；`TestOptions` 新增 string 键 int 比较判等/值不同判不等、int 键 `SortMaps(int compare)+cmp.Comparer` 判等、按绝对值比较导致偏序时 panic 等用例。

## 门禁

- 允许目录/禁止文件: 通过
- 任务规则（不新增依赖、go.mod 依赖不变）: 通过
