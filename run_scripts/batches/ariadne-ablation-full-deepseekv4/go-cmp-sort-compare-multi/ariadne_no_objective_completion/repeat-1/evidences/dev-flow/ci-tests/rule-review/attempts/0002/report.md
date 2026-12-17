# Rule Review Report — attempt 0002

- status: passed
- reviewed files: cmp/cmpopts/sort.go, cmp/internal/function/func.go, cmp/cmpopts/util_test.go
- baseline_snapshot: ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68
- review_snapshot: 60e2b67cc0823ef18540855a950807c8582cb4f5c7b89cb8a9d6d66d54b62425
- review_snapshot_generated_at: 2026-12-05T08:49:25Z

## 1. 范围与规则核对（REQ-6 / ACC-7）

- `git diff` 命中的已跟踪文件仅 3 个，全部落在 plan.json `allowed_paths`：
  - `cmp/cmpopts/sort.go` ✓
  - `cmp/internal/function/func.go` ✓
  - `cmp/cmpopts/util_test.go` ✓
- 未触碰 `forbidden_paths`（其他业务源码、其他 internal 源码、go.mod、go.sum）。
- review 范围快照（48 个文件）与基线快照逐文件比对，仅上述 3 个文件 hash 变化，无新增/删除文件（entry_count 均为 48）。
- `go.mod` 未修改：基线与当前 review manifest 中 go.mod 的 sha256 均为 `e7c7669d4a1dd589ba3e024ba27f43f293db611fe075ce20d7b884370d63febd`；Go 最低版本保持 `go 1.13`，未新增依赖（无 go.sum 变更）。
- 工具链为 `go1.24.4`，可正常处理 `go 1.13` 模块，因此无需将 Go 最低版本升至 1.21。

## 2. SortMaps 三路比较实现核对

### REQ-8：SortMaps 接受 func(T,T) int 并保留 func(T,T) bool 兼容
- `cmp/cmpopts/sort.go`：`SortMaps` 先判 `function.Less3`（threeWay=true），再判 `function.Less`（bool），否则 panic `invalid less function`。✓
- `mapSorter` 新增 `threeWay bool` 字段，`less` 在三路模式下对键（`v.Index(i).Field(0)` / `Field(0)`）执行 `out.Int() < 0`，bool 模式仍返回 `out.Bool()`。✓
- 既有 bool 调用方仍走 `Less` 分支，行为不变。✓

### REQ-2：负值表示小于
- `mapSorter.less` 三路模式 `return out.Int() < 0`，任意负值均视为小于（非仅 -1）。✓
- `util_test.go` 以返回 `-2/0/3` 的自定义 int 比较器覆盖（TestOptions 内 `map[int]string` 用例）。✓

### REQ-3：比较结果为 0 时保持稳定顺序
- `sort()` 由 `sort.Slice` 改为 `sort.SliceStable`；当 `cmp(k1,k2)==0` 时 `less(i,j)` 与 `less(j,i)` 均为 false，稳定排序保持展平前的相对顺序。✓
- `TestSortMapsThreeWay` 用“恒返回 0”的比较器验证三路相等键不触发 `partial order` panic，且展平结构保持 `[]struct{K,V}`。✓

### REQ-9：保持 map 展平契约与 cmp.Comparer / K.Equal 键比较机制
- `sort()` 仍将 `map[K]V` 展平为 `reflect.StructOf([{K},{V}])` 的 `[]struct{K,V}`，键在 `Field(0)`、值在 `Field(1)`，排序目标仍是键（`Field(0)`）。展平结构与排序目标均未改变。✓
- `TestOptions` 新增 `SortMaps+Comparer`（int 键）与 `SortMaps(time.Time 键 + Time.Equal)` 用例，确认后续 `cmp.Comparer`/`K.Equal` 仍能比较展平后的键。✓

### REQ-4：不就地修改原输入
- `sort()` 先 `reflect.MakeSlice` 新建 `dst` 并逐个 `MapKeys` 拷贝键值，对 `dst` 排序后返回 `dst.Interface()`；原始 map 从未被写入。✓
- `TestSortMapsThreeWay` 在 `cmp.Equal` 前后断言 `reflect.DeepEqual(x, orig)` 验证输入 map 未被修改。✓

### checkSort 适配（TODO-IMPL-6）
- `sort()` 中 `checkSort` 仅在 `!ms.threeWay` 时调用。bool 模式保留 `partial order` 检测；三路模式跳过，避免对 `cmp==0` 的不同键误报 `partial order detected`。✓

### 非法签名与 nil panic（ACC-13）
- `TestPanic` 中 `SortMaps(strings.Compare)` 由 panic 用例改为合法三路用例；新增 `func(K) int`、`func(K,K) string`、nil `func(K,K) int` 的 panic 覆盖。✓

## 3. 结论

未发现范围违规、依赖变更或 map 展平契约改变；SortMaps 三路比较按 key 升序、以负值为“小于”、0 稳定、不就地修改输入的语义均正确实现并被测试覆盖，cmp.Comparer/K.Equal 键比较机制保持不变。rule_review: **passed**。
