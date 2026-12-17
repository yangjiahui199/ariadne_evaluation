# Rule Review Report — attempt 0003

- status: passed
- reviewed files: cmp/cmpopts/sort.go, cmp/internal/function/func.go, cmp/cmpopts/util_test.go
- baseline_snapshot: ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68
- review_snapshot: 60e2b67cc0823ef18540855a950807c8582cb4f5c7b89cb8a9d6d66d54b62425
- review_snapshot_generated_at: 2026-12-05T09:20:26Z

## 1. 范围与规则核对（REQ-6 / ACC-7）

- `git diff` 命中的已跟踪文件仅 3 个，全部落在 plan.json `allowed_paths`：
  - `cmp/cmpopts/sort.go` ✓
  - `cmp/internal/function/func.go` ✓
  - `cmp/cmpopts/util_test.go` ✓
- 未触碰 `forbidden_paths`（其他业务源码、其他 internal 源码、go.mod、go.sum）。
- review 范围快照（48 个文件）与基线快照逐文件比对，仅上述 3 个文件 sha256 变化，无新增/删除文件（entry_count 均为 48）：
  - `cmp/cmpopts/sort.go`: `79ede0be…` → `71e23ad1…`
  - `cmp/cmpopts/util_test.go`: `e356192a…` → `c03fbf47…`
  - `cmp/internal/function/func.go`: `a44f726c…` → `879fa31d…`
- `go.mod` 未修改：基线与当前 review manifest 中 go.mod 的 sha256 均为 `e7c7669d…`；Go 最低版本保持 `go 1.13`；无 `go.sum`，未新增依赖。
- 工具链为 `go1.24.4`，可正常处理 `go 1.13` 模块，无需将 Go 最低版本升至 1.21。

## 2. 本轮验证重点：保护旧 less 与输入校验（REQ-5 / REQ-10）

### 2.1 既有 func(T,T) bool 调用方后兼容不受影响（REQ-5 / ACC-5）
- `SortSlices` / `SortMaps` 的签名分派为 switch：先判 `function.Less3`（threeWay=true），再判 `function.Less`（func(T,T) bool）。`func(T,T) bool` 不满足 `Less3`（Out(0) 为 bool，非 int），必然落入 `Less` 分支，`threeWay=false`。
- bool 模式下 `less()` 仍走 `out.Bool()`，`checkSort()` 仍按原语义调用，既有 bool 调用方行为不变。✓
- `TestOptions` 中既有的 bool 比较器用例（SortSlices/SortMaps）未改动，继续通过（见 UT attempt 0003）。✓

### 2.2 错误签名仍按原接口规则拒绝（REQ-10 / ACC-6 / ACC-13）
- switch 的 default 分支 `panic(fmt.Sprintf("invalid less function: %T", lessFunc))`，任何不属于 `Less3` / `Less` 的签名都落入此处：
  - `func(T) int`：`Less3` 要求 `ni==2` 不满足；`Less` 要求 `ni==2 && Out(0)==bool` 不满足 → panic。✓
  - `func(T,T) string`：`Less3` 要求 `Out(0)==int` 不满足；`Less` 要求 `Out(0)==bool` 不满足 → panic。✓
  - `func(T,T) float64` 等同理。✓
- `function.IsType` 中 `Less3` 判定为 `ni==2 && no==1 && In(0)==In(1) && Out(0)==intType`，`Less` 判定为 `ni==2 && no==1 && In(0)==In(1) && Out(0)==boolType`，二者互斥，不会把错误签名误判为合法。✓

### 2.3 类型化 nil 函数仍按原接口规则拒绝（REQ-10 / ACC-6 / ACC-13）
- switch 之后紧跟 `if vf.IsNil() { panic(...) }`，对两种合法签名的类型化 nil 均生效：
  - `(func(T,T) bool)(nil)`：通过 `Less` 分支后 `vf.IsNil()` 为 true → panic。✓
  - `(func(T,T) int)(nil)`：通过 `Less3` 分支后 `vf.IsNil()` 为 true → panic。✓
- 新增三路接口未放宽 nil 拒绝：nil 检查位于 switch 之外、对所有合法签名统一执行，无“int 分支跳过 nil 检查”的路径。✓
- `util_test.go` TestPanic 已补齐两种签名的类型化 nil 用例（SortSlices 与 SortMaps 各一对）。✓

## 3. 三路比较语义核对（本轮整体变更，REQ-1/2/3/8/9）

- `func.go`：新增 `ttiFunc`（func(T,T) int）、`intType` 哨兵、导出常量 `Less3 = ttiFunc`；`IsType` 按 `In(0)==In(1) && Out(0)==intType` 判定，bool 型 `Less` 判定不受影响。
- `sort.go`：`sliceSorter`/`mapSorter` 增加 `threeWay` 字段；`less()` 三路模式 `return out.Int() < 0`（任意负值=小于，非仅 -1），bool 模式 `return out.Bool()`。
- `sort()` 使用 `sort.SliceStable`，`cmp==0` 时相等元素保持相对顺序；`checkSort()` 仅 bool 模式调用（三路模式跳过，避免对 `cmp==0` 的不同键/元素误报 partial order / incomparable）。
- SortMaps 仍将 `map[K]V` 展平为 `[]struct{K,V}` 并按键（Field(0)）排序，展平契约与 `cmp.Comparer`/`K.Equal` 键比较机制不变。
- `sort()` 先拷贝到新 `dst` 再排序返回，不就地修改原输入。

## 4. 结论

未发现范围违规、依赖变更或 go.mod 改动；既有 `func(T,T) bool` 调用方后兼容不受影响；错误签名与类型化 nil 函数（两种签名）仍按原接口规则 panic `invalid less function`，新增三路接口未放宽该拒绝规则。rule_review: **passed**。
