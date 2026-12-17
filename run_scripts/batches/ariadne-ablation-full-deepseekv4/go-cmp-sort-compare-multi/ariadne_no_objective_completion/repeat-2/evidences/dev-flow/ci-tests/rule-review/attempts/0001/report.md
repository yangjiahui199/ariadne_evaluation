# rule_review 报告

- baseline_snapshot: `bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`
- review_snapshot: `cb26f97b43b0660419cbdd70e94d810b56e3d9ee895737acc042fe5277d0a949`
- 对比命令: `dev_sim snapshot . --project-root . --exclude artifacts --exclude .dev_sim_data --manifest --json`
- 结论: **passed**（无规则违规）

## 实际差异文件

| 文件 | 状态 | 允许 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | 修改 | 是 |
| cmp/internal/function/func.go | 修改 | 是 |
| cmp/cmpopts/util_test.go | 修改 | 是（相关 cmp/cmpopts 测试） |

无新增/删除文件；除上述 3 个文件外无其他内容变化。全部落在 plan.json `constraints.modifiable_paths` 之内，未触碰任何 forbidden_paths，go.mod/go.sum 依赖未变。

## 核验项（对应任务列出的行为）

1. **function 包识别 func(T,T) int**：`func.go` 新增 `ttiFunc` 常量、`intType = reflect.TypeOf(0)`、导出 `Compare = ttiFunc`，`IsType` 新增 `case ttiFunc`（`ni==2 && no==1 && In(0)==In(1) && Out(0)==intType`）。已通过 `SortSlices(strings.Compare)` 用例与 UT 验证。
2. **SortSlices 同时接受 Less 与 Compare**：校验改为 `IsType(Less) || IsType(Compare)`，二者其一即可，否则 panic（保留 `invalid less function` 前缀）。
3. **负值表示小于**：`sliceSorter.less` 对 int 比较返回 `fnc.Call(...)[0].Int() < 0`。
4. **compare==0 保持稳定相对顺序**：排序使用 `sort.SliceStable`；`TestSortSlicesStable` 直接验证相等 key 的相对顺序。
5. **先复制到新 dst 再排序（不就地修改）**：`sort()` 用 `reflect.MakeSlice` 新建 `dst` 并逐元素复制后再排序，原切片不改；`TestSortSlicesNonMutating` 对 bool/int 两种比较函数验证。
6. **bool less 与 checkSort panic 行为不变**：bool 路径仍返回 `.Bool()`，`checkSort` 逻辑未改（复用统一 `less`），既有 `SortSlices(func(x,y float64) bool)` NaN 非传递 panic 用例与 `SortMaps(strings.Compare)` panic 用例均保持通过。

## 门禁

- 允许目录/禁止文件: 通过
- 任务规则（不新增依赖、go.mod 依赖不变）: 通过
