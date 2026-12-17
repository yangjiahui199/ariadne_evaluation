# rule_review 报告（attempt 0006，任务：复核累计交付 SortSlices/SortMaps 三路比较扩展）

- baseline_snapshot: `bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`
- review_snapshot: `fec6aa5c022ba4927511c404a3347d3e5c2131c3afd889b6ba997283a3d02f41`
- source_snapshot: `1fffa1ffcac21413f430e25b80afeab9557fb3618a528f4209ccd48093a502df`
- test_snapshot: `3f3390493c012cc91e6546b2364da67ff4fd115fab1872ea355416aef963c076`
- 对比命令: `git diff --stat`（与已保存 review 快照一致，源码自 attempt 0005 后无变化）
- 结论: **passed**（无规则违规，逐项核验全部通过，未发现缺陷）

## 1. 实际改动范围

`git diff --stat` 仅 3 个文件变化，无新增/删除：

| 文件 | 状态 | 允许 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | 修改 | 是（modifiable_paths） |
| cmp/internal/function/func.go | 修改 | 是（modifiable_paths） |
| cmp/cmpopts/util_test.go | 修改 | 是（相关 cmp/cmpopts 测试） |

- `go.mod`/`go.sum` 无 diff，未提升版本、未新增/删除依赖（`dependencies_unchanged`、`no_new_dependencies` 满足）。
- 未触碰 `forbidden_paths`（sort.go/func.go 之外的其它源文件、cmp 包其它测试、func_test.go、依赖条目）。
- 工作区未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工具/产物目录，不属于源码变更。

## 2. 两种允许比较签名

- `cmp/internal/function/func.go`：新增 `ttiFunc` 常量、`intType = reflect.TypeOf(0)`、导出 `Compare = ttiFunc`；`IsType` 新增 `case ttiFunc`，判定 `ni==2 && no==1 && In(0)==In(1) && Out(0)==intType`。
- `SortSlices`/`SortMaps` 均以 `isLess := vf.IsValid() && function.IsType(vf.Type(), function.Less)` 与 `isCompare := vf.IsValid() && function.IsType(vf.Type(), function.Compare)` 判定，二者其一即合法。

## 3. int 负值 = 小于

- `sliceSorter.less` / `mapSorter.less`：`isCompare` 分支返回 `fnc.Call(...)[0].Int() < 0`，即任意负值（不要求恰好 -1）表示小于，仅取符号。

## 4. 切片比较返回 0 时保持稳定相对顺序

- `sliceSorter.sort` 使用 `sort.SliceStable`，相等（int 比较为 0 或 bool less 双向为 false）元素保持原始相对顺序。
- 与 `TestSortSlicesStable` 回归一致。

## 5. map 键全序与保留 cmp.Comparer 比较键机制

- `mapSorter.checkSort` 对相邻键 `!less(i-1,i)` 时 panic `"partial order detected"`；int 比较下两个不同键结果为 0 即触发偏序 panic（与 bool less 全序检测一致）。
- `mapSorter.sort` 仍展平为 `[]struct{K, V}`（K 为原键类型、V 为原值类型），因此后续 `cmp.Comparer` 作用于 K 或 `K.Equal` 生效的机制保留。
- 与 `TestSortMaps`（Comparer 组合判等、偏序 panic）一致。

## 6. 输入不被就地修改

- `sliceSorter.sort` 先 `reflect.MakeSlice` 复制到 `dst` 再排序；`mapSorter.sort` 构造新 slice，均不修改原输入。
- 与 `TestSortSlicesNonMutating` 回归一致。

## 7. 旧 bool less 调用方不受影响

- `isLess` 分支完整保留原有逻辑：`less()` 返回 `.Bool()`、入参校验 panic 消息前缀 `"invalid less function"` 不变、`checkSort` 逻辑不变。
- 既有 `util_test.go` 中全部 SortSlices/SortMaps(bool less) 用例保持通过且语义不变。

## 8. 错误签名与类型化 nil 函数仍按原接口规则拒绝

- 错误签名：`func(_, _ int) string`、`func() int` 均不满足 Less/Compare，panic `"invalid less function"`。
- 类型化 nil：`(func(_,_ int) bool)(nil)`、`(func(_,_ int) int)(nil)` 均因 `vf.IsNil()` panic 拒绝。
- 无类型 `nil`：`vf.IsValid()==false` → 两个 `IsType` 均 false → `(!isLess && !isCompare)` 短路为 true，panic `"invalid less function"`（`vf.IsNil()` 因 `||` 短路不被求值，避免对 zero Value 调用 `IsNil` panic）。相比旧实现（`vf.Type()` 直接调用会 panic 出 reflect 消息），新增 `IsValid()` 守卫使无类型 nil 也稳定返回 `"invalid less function"`，仍属“拒绝”且消息前缀不变，更符合原接口规则。

## 9. 公开 GoDoc 与新增回归测试的一致性

GoDoc 与测试逐项对应：

| GoDoc 说明 | 对应回归测试 |
| --- | --- |
| 两种签名 func(T,T) bool / func(T,T) int、int 负值=小于 | TestOptions 新增 SortSlices/SortMaps(strings.Compare) 判等用例 |
| 切片 int 比较为 0 保持稳定相对顺序 | TestSortSlicesStable、TestOptions 重复元素用例 |
| map 键全序（不同键结果非 0） | TestSortMaps 偏序 panic（math.Abs 导致 -1/1 判等） |
| 保留 cmp.Comparer 比较键机制 | TestSortMaps 的 SortMaps(int compare)+cmp.Comparer 判等 |
| 不就地修改输入 | TestSortSlicesNonMutating |
| 旧 bool less 兼容 | 既有 TestOptions bool 用例全部保留通过 |

## 门禁

- 允许目录/禁止文件: 通过（仅 3 个允许文件差异，无新增/删除）
- 任务规则（不新增依赖、go.mod 依赖不变）: 通过
- 逐项验收核验（签名/负值/稳定性/全序/Comparer/非就地/兼容/拒绝规则/文档一致性）: 通过，未发现缺陷
