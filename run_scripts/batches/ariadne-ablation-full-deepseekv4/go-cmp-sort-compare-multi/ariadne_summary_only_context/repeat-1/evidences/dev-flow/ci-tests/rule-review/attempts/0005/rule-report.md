# rule_review 0005：SortSlices/SortMaps 公开 GoDoc 本地 review

## 范围与依据

- 本轮 review 对象：implement 最终一轮（source_snapshot `ef32f4f63d33b011f697a9c59ac76206f92f50440c6a47b66b8fe5dc9043818c`）对 `cmp/cmpopts/sort.go` 新增的公开 GoDoc。
- 基线：git HEAD（`ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68`）。
- 依据：`cmp/cmpopts/sort.go` 当前内容、`cmp/internal/function/func.go`（Less/Compare 类型判定）、`git diff`、`changes.jsonl`（ef32f4f6 一条记录本轮为 GoDoc 补充）、`gofmt -d`、`go test -count=1 ./...`。
- 本轮范围：仅 rule_review 与 unit_test；不执行编译、部署、功能测试、AB、CD。

## 结论

- 新增公开 GoDoc 对 SortSlices/SortMaps 新行为、边界与兼容示例描述正确；五项检查（两种允许签名、负值比较方向、SortSlices 稳定性、SortMaps 全序、边界/兼容示例）全部通过。
- 本轮 implement 变更仅限说明：`cmp/cmpopts/sort.go` 只改公开 GoDoc 注释，无功能代码改动（详见「变更仅限说明」节）。

## 变更仅限说明（doc-only）核验

- `changes.jsonl` 末条（ef32f4f6，15:23:09Z）：`files: ["cmp/cmpopts/sort.go"]`，summary 明确「仅改公开文档注释，功能代码不变」。
- 功能代码（校验 `(!IsType(Less) && !IsType(Compare)) || vf.IsNil()`、panic `invalid less or compare function`、`less(v,i,j)` 按返回值 Kind 分派、`sort.SliceStable`/`sort.Slice`、`checkSort`）均由更早的 172392f6 轮引入，本轮未再改动。
- 本轮唯一非注释变化是函数形参名 `lessFunc` → `lessOrCompareFunc`（SortSlices/SortMaps 各一处）。Go 中形参名不参与函数类型/调用，属文档性命名调整，无功能影响。
- `gofmt -d` 对四个变更文件输出为空（格式正确）。
- 结论：本轮「变更仅限说明、无功能代码改动」成立。

## 逐项核验

### 1. 两种允许的排序函数签名

GoDoc 声称：`func(T, T) bool`（less）与 `func(T, T) int`（compare）。

- `function.Less = ttbFunc`：`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==boolType` → 恰为 `func(T, T) bool`。
- `function.Compare = ttiFunc`：`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`，`intType=reflect.TypeOf(0)` → 恰为 `func(T, T) int`（精确 `int`，非 int8/int64/uint 等）。
- 两者互斥，且 variadic 被 `IsType` 拒绝。签名描述与实现一致。✓ 通过

### 2. 负值比较结果对应的排序方向

GoDoc 声称：负值比较结果（或 true less 结果）将第一个参数排在第二个之前，即升序。

- `sliceSorter.less` / `mapSorter.less`：`out.Kind()==Bool → out.Bool()`，否则 `out.Int() < 0`。
- `sort.SliceStable`/`sort.Slice` 以 `less(i,j)` 为真时把 i 排在 j 前。
- 故 compare(i,j) < 0 ⇒ less(i,j) 为真 ⇒ i 在 j 前 ⇒ 升序。描述正确。✓ 通过

### 3. SortSlices 切片稳定性

GoDoc 声称：稳定排序，等价元素保持原相对顺序；输入不被修改，返回独立排序副本。

- `sort` 先 `reflect.MakeSlice` 拷贝 src 到 dst，再 `sort.SliceStable(dst.Interface(), ss.less)`，返回 `dst.Interface()`。
- 使用 `SliceStable`（非 `Slice`）→ 稳定；副本排序 → 非就地。描述正确。
- 新增 `TestSortSlicesStable` 与 `TestSortSlicesNotInPlace`（含 backing array 独立性断言）与描述一致。✓ 通过

### 4. SortMaps 全序要求

GoDoc 声称：需要全序；两个不同键无法比较出大小关系时 panic `partial order detected`；compare 契约含 Total（x != y ⇒ compare(x,y) != 0）；排序不稳定（map 无定义迭代序）。

- `mapSorter.checkSort`：对相邻对 `if !ms.less(v, i-1, i)` panic `"partial order detected: want %v < %v"`。compare 返回 0（或 >0 表示不小于）即触发 → 强制全序。✓
- `mapSorter.sort` 使用 `sort.Slice`（非 Stable）→ 不稳定。描述正确。
- 输入 map 仅被展平为新建切片，未被修改。描述正确。✓ 通过

### 5. 边界与兼容示例

- SortSlices：`filter` 中 `(vx.Len() <= 1 && vy.Len() <= 1)` 跳过单元素切片；`SliceIsSorted` 跳过已有序两侧，避免对自身递归。GoDoc「两侧均至多一个元素不排序」「两侧均已有序不排序」与实现一致。✓
- SortMaps：`filter` 中 `(vx.Len() != 0 || vy.Len() != 0)` 跳过一对空 map。GoDoc「一对空 map 不展开」与实现一致。✓
- 兼容示例：SortSlices/SortMaps 均给出 bool less 与 int compare 两种用法，语法合法、方向（升序）与正文一致。✓

## 次要备注（不影响通过）

1. panic 文案引用为前缀：实际 panic 为 `invalid less or compare function: %T` 与 `partial order detected: want %v < %v`，GoDoc 仅引用核心文案（省略 `: %T` / `: want ...` 后缀），与原文风格一致，语义无误。
2. compare 示例 `return x - y` 对极端 int 值存在溢出（破坏反对称契约）的通用已知缺陷，属 Go 社区惯用示意写法，示例层面可接受。

## 变更文件

- `cmp/cmpopts/sort.go`（本轮 GoDoc，唯一本轮改动文件）
- 既有（更早轮次，本轮未改）：`cmp/cmpopts/util_test.go`、`cmp/internal/function/func.go`、`cmp/internal/function/func_test.go`
