# rule_review 报告（attempt 0003）

- 检查时间：2026-12-04T13:29:01Z
- 对比基线：`git diff` 工作区相对 HEAD；需求范围见 `artifacts/dev-flow/requirement-plans/plan.json`。
- 说明：当前工作区实现为**双签名版本**（`func(T,T) bool` 旧 less 与 `func(T,T) int` 新 compare 同时兼容，panic 文案 `invalid less or compare function`），
  与 `plan.json`/`implementation.json` 一致；此前的 rule-review attempt 0002 描述的是更早的「仅 compare」版本（source_snapshot `d01e3a86…`），已失效，本次按当前代码重新 review。

## 1. 规则门禁（允许文件 / 禁止文件 / 依赖）

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| 变更文件仅限允许范围 | 通过 | `git diff --name-only` 仅 4 个文件，全部在允许列表内 |
| 不修改其它源文件 | 通过 | `git status --porcelain` 仅 4 个 `.go` 文件改动；新增的 `artifacts/`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/` 为工作流产物目录，非源码 |
| go.mod 无改动 | 通过 | `go.mod` 仍为 `module github.com/google/go-cmp` + `go 1.13`，无 `require` |
| 未新增依赖 | 通过 | 无 `go.mod` 变更；源码仅使用标准库（reflect/sort/strings/math） |

变更文件清单（全部命中允许范围）：
- `cmp/cmpopts/sort.go`
- `cmp/cmpopts/util_test.go`
- `cmp/internal/function/func.go`
- `cmp/internal/function/func_test.go`

结论：规则门禁通过。

## 2. 四项核心确认

### 2.1 `func(T,T) bool` 旧 less 向后兼容未被破坏

- `cmp/internal/function/func.go` 中 `Less = ttbFunc`（`func(T,T) bool`）保持不变，`IsType` 的 `ttbFunc` 分支未改动。
- `SortSlices`/`SortMaps` 入参校验改为 `(!IsType(Less) && !IsType(Compare)) || vf.IsNil()`：合法的旧 `func(T,T) bool` 仍被接受。
- `sliceSorter.less`/`mapSorter.less` 按返回值 Kind 分派：`if out.Kind() == reflect.Bool { return out.Bool() }`，bool 路径与原 `[0].Bool()` 语义完全一致。
- `util_test.go` 中全部旧 bool less 用例均保留且通过（如 `SortSlices(func(x, y int) bool { return x < y })`、`SortMaps(func(x, y time.Time) bool { return x.Before(y) })`）。
- 结论：向后兼容成立。

### 2.2 错误函数签名仍按原接口规则拒绝

- `func(x, y int) string`：非 `Less`（返回 string 非 bool）且非 `Compare`（返回 string 非 int）→ panic `invalid less or compare function`（`util_test.go` TestPanic 已断言）。
- 变参函数：`IsType` 前置 `t.IsVariadic()` 返回 false → 拒绝（`func_test.go` TestIsType 的 `Variadic` 用例）。
- 参数类型不一致：`ttiFunc` 要求 `t.In(0) == t.In(1)`，`func(x int, y string) int` 不匹配（`func_test.go` TestIsType 的 `CompareMismatched` 用例）。
- 返回类型非 `int`：`Compare` 要求 `t.Out(0) == intType`（`intType = reflect.TypeOf(0)`，即精确 `int`，不含 int32/int64）。
- 结论：错误签名仍被拒绝，判定规则与 `Less` 原接口一致（仅新增 `Compare` 分支）。

### 2.3 类型化 nil 函数仍按原接口规则拒绝

- `SortSlices((func(_, _ int) bool)(nil))` 与 `SortSlices((func(_, _ int) int)(nil))`：`reflect.ValueOf(...)` 得到 Kind=Func 的 nil Value，`vf.IsNil()` 为 true → panic `invalid less or compare function`。
- `SortMaps` 同样覆盖 bool-nil 与 int-nil 两种类型化 nil（`util_test.go` TestPanic 已断言）。
- 结论：类型化 nil 仍由 `vf.IsNil()` 拒绝，语义未变。

### 2.4 变更范围限定在允许文件内

- 仅上述 4 个允许文件发生变更；无其它源文件、无新增 `.go` 文件、`go.mod` 未变。

## 3. 代码 review 要点

### cmp/internal/function/func.go
- 新增 `ttiFunc`（`func(T, T) int`）与导出 `Compare`；`intType = reflect.TypeOf(0)`。
- `IsType` 的 `ttiFunc` 分支：`ni == 2 && no == 1 && t.In(0) == t.In(1) && t.Out(0) == intType`，判定正确。

### cmp/cmpopts/sort.go
- `SortSlices`/`SortMaps` 校验与 panic 文案同步改为双签名（Less OR Compare），二者一致。
- `less` 方法按返回 Kind 分派 bool/int；因 `Compare` 已限定 `Out(0)==int`，`out.Int()` 安全。
- `sliceSorter.sort` 仍 `reflect.MakeSlice` 拷贝后用 `sort.SliceStable`（稳定、非就地，文档已明确）；`mapSorter.sort` 仍展平为 `[]struct{K,V}` 并用 `sort.Slice`（不稳定），`mapSorter.less` 读 `Field(0)`（键 K）。
- `checkSort` 实现未变（sliceSorter 保留等价段检测、mapSorter 保留 `partial order detected` 全序检测），bool 与 compare 均通过 `less(...) < 0` 映射为相同语义。

### 测试
- `cmp/cmpopts/util_test.go`：保留 bool less 用例并新增 int compare 用例；`compareFloat64` 显式定义 NaN 顺序；TestPanic 断言非法签名/类型化 nil 的 `invalid less or compare function`；新增 `TestSortSlicesStable`、`TestSortSlicesNotInPlace`、`TestSortMapsPartialOrder`。
- `cmp/internal/function/func_test.go`：新增 `TestIsType` 覆盖 Compare/Less/变参/参数不一致。

## 4. go.mod 与依赖核验

- `go.mod` 当前为 `module github.com/google/go-cmp` + `go 1.13`，无 `require` 依赖，**未被改动**。
- 任务条件「go.mod 如有改动仅将 Go 最低版本升至 1.21 且未新增依赖」：本次 go.mod 无改动，条件空满足，无需升版本、无新依赖。
- 本机工具链 `go1.24.4 linux/amd64`；`time.Time.Compare`（Go 1.20 引入）在现行工具链 + `go 1.13` 指令下可正常编译。

## 5. 结论

- 规则门禁：通过。
- 四项核心确认（旧 less 向后兼容 / 错误签名拒绝 / 类型化 nil 拒绝 / 变更范围限定允许文件）均成立。
- go.mod 无改动、无新依赖；单元测试全量通过（`go test -count=1 ./...` 退出码 0，见 unit-test/attempts/0003）。
