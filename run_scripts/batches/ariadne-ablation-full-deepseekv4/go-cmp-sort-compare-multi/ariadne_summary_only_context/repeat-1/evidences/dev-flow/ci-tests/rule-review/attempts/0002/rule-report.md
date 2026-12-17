# rule_review 报告（attempt 0002）

- 检查时间：2026-12-04T12:28:30Z
- 对比基线：`git diff` 工作区相对 HEAD；计划范围见 `artifacts/dev-flow/requirement-plans/plan.json`。
- 与前次（attempt 0001）差异：本次实现已把 SortMaps 由 `func(T, T) bool` 改为 `func(T, T) int`（三路比较），
  因此 attempt 0001（其 source_snapshot 为 `7362d765…`，仅改 SortSlices）已失效，必须按当前代码重新 review。

## 1. 规则门禁（允许目录 / 禁止文件 / 任务规则）

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| 变更文件仅限 `plan.json constraints.allowed_files` | 通过 | `git diff --name-only` 仅 4 个文件，全部在允许列表内 |
| 不修改其它源文件 | 通过 | 变更仅 4 个允许文件；`git ls-files --others --exclude-standard` 无新增 `.go` 文件 |
| 不修改 `go.mod` 依赖 | 通过 | `go.mod` 未变更（`module github.com/google/go-cmp`，`go 1.13`，无 require 依赖） |
| 不新增依赖 | 通过 | 无 `go.mod` 变更，无新 import 依赖（仅用已有 reflect/sort 标准库） |

变更文件清单（全部命中 `allowed_files`）：
- `cmp/cmpopts/sort.go`
- `cmp/cmpopts/util_test.go`
- `cmp/internal/function/func.go`
- `cmp/internal/function/func_test.go`

结论：规则门禁通过。

## 2. 四项核心确认

### 2.1 SortMaps 与 SortSlices 采用相同比较约定且按键排序（REQ-8）

- `SortSlices` 与 `SortMaps` 的入参均通过 `function.IsType(vf.Type(), function.Compare)` 校验，
  只接受 `func(T, T) int`；两者的 panic 文案均为 `invalid compare function`，一致。
- 两者排序谓词均为 `compare(...) < 0`（负值=小于、0=等价、正值=大于），比较约定一致。
- `mapSorter.compare` 读取 `v.Index(i).Field(0)` / `v.Index(j).Field(0)`，即展平结构体 `struct{K, V}` 的
  **K 字段**，因此 SortMaps 按 map 的键 K 排序；`sliceSorter.compare` 读取 `v.Index(i)` / `v.Index(j)`（元素 V）。
- SortMaps 使用 `sort.Slice`（不稳定排序，map 无原始顺序，符合文档与 TODO-8）；SortSlices 使用
  `sort.SliceStable`（稳定排序，符合 REQ-2）。

### 2.2 展平后 cmp.Comparer / K.Equal 仍能比较键（REQ-9）

- `mapSorter.sort` 的展平实现未变：`outType = reflect.StructOf([{K: key}, {V: elem}])`，
  `dst = reflect.MakeSlice(reflect.SliceOf(outType), …)`，每个 `struct{K, V}` 的 `Field(0)` 为键、`Field(1)` 为值。
- 展平后 `cmp.Equal` 面对 `[]struct{K, V}`，仍可对 K 应用 `cmp.Comparer` 或调用 K 的 `Equal` 方法；
  排序比较函数只负责排序，不替代键的相等性判定。
- `util_test.go` 中 int 键映射 + `cmp.Comparer` 等价键用例仍存在（三路比较 + `cmp.Comparer`，`wantEqual=true`），
  `time.Time` 用例验证 `Time.Equal`（`x.Compare(y)` 三路比较 + `wantEqual=true`），`MyTime` 不可赋值用例仍为 `false`。

### 2.3 map 展平（flatten）契约未变

- map[K]V 仍展平为排序后的 `[]struct{K, V}`，K、V 字段结构未变；`filter` 仍按 `vx.Type().Key().AssignableTo(ms.in)` 匹配键类型。
- 输入 map 不被就地修改；只读展平到新切片后排序返回。

### 2.4 改动均落在允许范围内

- 仅 4 个允许文件发生变更；无新增/删除其它源文件；`go.mod` 未改。

## 3. 代码 review 要点

### cmp/internal/function/func.go
- 新增 `ttiFunc`（`func(T, T) int`）与导出 `Compare`；`intType = reflect.TypeOf(0)`（即 `int`）。
- `IsType` 的 ttiFunc 分支：`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`。判定正确：
  `strings.Compare`（`func(string,string) int`）匹配；`func(int,string) int` 因 `In(0)!=In(1)` 不匹配；变参被前置拒绝。
- 保留 `Less = ttbFunc`，维持向后兼容。

### cmp/cmpopts/sort.go
- `sliceSorter.compare` / `mapSorter.compare` 使用 `fnc.Call(...)[0].Int()`：因 `Compare` 已限定 `Out(0)==int`，`.Int()` 安全。
- `filter` 的 `SliceIsSorted` 谓词改为 `ss.compare(...) < 0`，与三路比较语义一致。
- `sort` 均先拷贝（`reflect.MakeSlice` / 展平到新切片）再排序，不就地修改输入；SortSlices 用 `SliceStable`。
- `checkSort` 以 `compare(v, i-1, i) < 0` 判定上升边界，以 `compare == 0` 界定等价段；等价段首尾
  `compare(v, start, i-1) != 0` 时 panic `incomparable values detected`（mapSorter 由旧的 `partial order detected`
  严格全序校验改为与 sliceSorter 一致的等价段校验，符合 TODO-8）。

### cmp/cmpopts/util_test.go / cmp/internal/function/func_test.go
- `compareFloat64` 显式定义 NaN 顺序（NaN 最大、NaN==NaN），为合法全序，替代旧 bool-less 的 NaN panic 用例。
- `TestPanic`：`strings.Compare` 对 SortSlices/SortMaps 由非法变合法；非法签名（`func(int,int) bool`）与
  nil `func(int,int) int` 均断言 `invalid compare function`。
- 新增 `TestSortSlicesStable`、`TestSortSlicesNotInPlace`、`TestSortMapsIncomparable`、`func_test.go` 的 `TestIsType`。

## 4. 说明与更正

- attempt 0001 报告中关于 `checkSort` 的“off-by-one（原实现为 `start = i - 1`）”观察有误：
  经 `git show HEAD:cmp/cmpopts/sort.go` 核实，本仓库基线即为 `start = i`（非 `i - 1`）。本次改动忠实保留了
  基线的 `start = i` 行为，未引入新的回归；等价段最后一段不被校验、`start` 指向等价段第二个元素这两点均为
  基线既有行为，仅属防御性检测的既有局限，对正确三路比较器无影响（不会误 panic），非阻塞。

## 5. go.mod 与工具链核验（REQ-6）

- `go.mod` 当前为 `module github.com/google/go-cmp` + `go 1.13`，无 `require` 依赖，未被改动。
- 本机工具链 `go1.24.4 linux/amd64`；`go test -count=1 ./...` 全量通过（见 unit-test/attempts/0002），
  证明 `time.Time.Compare`（Go 1.20 引入）等用法在现行工具链 + `go 1.13` 指令下可正常编译。
- 结论：无需提升 go.mod 最低 Go 版本（保持 1.13，未超出 1.21），也无需新增依赖。

## 6. 结论

- 规则门禁：通过。
- 四项核心确认（相同比较约定按键排序 / cmp.Comparer 仍能比较键 / 展平契约未变 / 改动在允许范围内）均成立。
- 变更符合 REQ-1..REQ-9；未新增依赖；go.mod 未变。
