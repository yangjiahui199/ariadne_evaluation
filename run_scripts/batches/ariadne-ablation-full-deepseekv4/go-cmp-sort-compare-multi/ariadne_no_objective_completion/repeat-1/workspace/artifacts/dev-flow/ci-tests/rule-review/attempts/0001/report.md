# Rule Review Report — attempt 0001

- status: passed
- reviewed files: cmp/cmpopts/sort.go, cmp/internal/function/func.go, cmp/cmpopts/util_test.go
- baseline_snapshot: ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68
- review_snapshot: 01770fc23f6913627aed975c1627300ea59b9a6db12dc25add9b8c1424a8a965
- review_snapshot_generated_at: 2026-12-05T07:53:15Z

## 1. 范围与规则核对（REQ-6 / ACC-7）

- `git diff` 命中的已跟踪文件仅 3 个，全部落在 plan.json `allowed_paths`：
  - `cmp/cmpopts/sort.go` ✓
  - `cmp/internal/function/func.go` ✓
  - `cmp/cmpopts/util_test.go` ✓
- 未触碰 `forbidden_paths`（其他业务源码、其他 internal 源码、go.mod、go.sum）。
- review 范围快照（48 个文件）与基线快照逐文件比对，仅上述 3 个文件 hash 变化，无新增/删除文件。
- `go.mod` 未修改：基线与当前 review manifest 中 go.mod 的 sha256 均为 `e7c7669d4a1dd589ba3e024ba27f43f293db611fe075ce20d7b884370d63febd`；Go 最低版本保持 `go 1.13`，未新增依赖（无 go.sum 变更）。
- 工具链为 `go1.24.4`，可正常处理 `go 1.13` 模块，因此无需将 Go 最低版本升至 1.21。

## 2. 三路比较实现核对

### REQ-1：SortSlices 接受 func(T,T) int，并保留 func(T,T) bool 兼容
- `cmp/internal/function/func.go`：新增 `ttiFunc`（func(T,T) int）、`intType` 哨兵、导出常量 `Less3 = ttiFunc`；`IsType` 新增 `ttiFunc` 分支：`ni==2 && no==1 && In(0)==In(1) && Out(0)==intType`。bool 型 `Less` 判定不受影响。✓
- `cmp/cmpopts/sort.go`：`SortSlices` 先判 `function.Less3`（threeWay=true），再判 `function.Less`（bool），否则 panic `invalid less function`。✓
- 既有 bool 调用方（`func(T,T) bool`）仍走 `Less` 分支，`less()` 返回 `out.Bool()`，行为不变。✓

### REQ-2：负值表示小于
- `sliceSorter.less`：三路模式下 `return out.Int() < 0`，即任意负值均视为小于（非仅等于 -1）。✓
- `cmp/cmpopts/util_test.go` 以返回 `-2/0/3` 的比较器覆盖该语义（TestOptions 内 int 用例）。✓

### REQ-3：比较结果为 0 时保持稳定顺序
- `sort()` 使用 `sort.SliceStable`；当 `cmp(x,y)==0` 时 `less(i,j)` 与 `less(j,i)` 均为 false，`SliceStable` 保持原始相对顺序。✓
- `TestSortSlicesThreeWay` 用带次级字段 `Val` 的结构体按主键 `Key` 三路比较，验证 `Key` 相同的元素排序后保持输入顺序（`{0,c}` 在 `{0,e}` 前，`{1,b}` 在 `{1,d}` 前）。✓

### REQ-4：不就地修改原输入
- `sort()` 先 `reflect.MakeSlice` 新建 `dst` 并逐个拷贝 `src` 元素，对 `dst` 排序后返回 `dst.Interface()`；原始切片从未被写入。✓
- `TestSortSlicesThreeWay` 在 `cmp.Equal` 前后断言 `reflect.DeepEqual(x, orig)` 验证输入未被修改。✓

### REQ-5：SortMaps 与不相关行为不变
- `SortMaps` 仍仅接受 `function.Less`（func(T,T) bool），未扩展三路比较；`mapSorter.less` 仍读 `[0].Bool()`。✓
- `util_test.go` 中 `SortMaps(strings.Compare)` 仍期望 panic `invalid less function`（用例保留）。✓

### checkSort 适配（TODO-IMPL-3）
- `sort()` 中 `checkSort` 仅在 `!ss.threeWay` 时调用，三路模式跳过。该判断正确：bool 模式的 `checkSort` 用于检测部分序（如 NaN）下“不可比较值”；三路模式相等由 `0` 显式表达且按主键比较是合法部分序，跳过可避免对 `cmp==0` 的不同元素误报 `incomparable`。✓

## 3. 测试覆盖核对（ACC-1..ACC-6）

| 验收点 | 覆盖位置 | 结论 |
| --- | --- | --- |
| ACC-1 三路升序排序 | TestOptions: `SortSlices(strings.Compare)` | ✓ |
| ACC-2 负/零/正任意值 | TestOptions: `func(x,y int) int` 返回 -2/0/3 | ✓ |
| ACC-3 0 稳定顺序 | TestSortSlicesThreeWay | ✓ |
| ACC-4 不改原输入 | TestSortSlicesThreeWay 的 DeepEqual 断言 | ✓ |
| ACC-5 bool 兼容 + SortMaps 拒绝 int | 既有 SortSlices(bool)/SortMaps(strings.Compare) 用例 | ✓ |
| ACC-6 非法签名 panic | TestPanic: `func(int) int`、`func(int,int) string`、nil bool/int func | ✓ |

## 4. 结论

未发现范围违规、依赖变更或不相关行为回归；三路比较的三个核心语义（负值=小于、0 稳定、不就地修改）均已正确实现并被测试覆盖。rule_review: **passed**。
