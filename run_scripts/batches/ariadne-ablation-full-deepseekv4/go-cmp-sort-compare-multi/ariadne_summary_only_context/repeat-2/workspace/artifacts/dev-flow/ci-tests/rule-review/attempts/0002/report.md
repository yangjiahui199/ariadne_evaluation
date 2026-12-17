# Rule Review — attempt 0002

## 结论：passed

对当前工作区实际变更（`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`）做本地 review，逐项核对有效需求（req-1~req-12，本次重点 req-8~req-12 的 SortMaps 扩展）与允许范围。未发现违规。

## 快照与范围

- baseline_snapshot：`bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`
- review_snapshot：`f164aff684131803a89d601b155c451427205e394912027347496980b15d86d9`
- review_snapshot_generated_at：`2026-12-04T13:15:45Z`
- 基线→当前 manifest 差异：仅 3 个文件内容变化，0 新增、0 删除。

## 变更范围核对（越界检查）

- 允许文件：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`
- 实际修改文件（`git diff --name-only` + baseline/review manifest 差异）：
  - `cmp/cmpopts/sort.go`（MODIFIED）
  - `cmp/internal/function/func.go`（MODIFIED）
  - `cmp/cmpopts/util_test.go`（MODIFIED）
- 越界文件：无。`go.mod` 未改动，无新增依赖。`cmp/cmpopts/example_test.go`、`cmp/internal/function/func_test.go` 等禁止文件未改动。

## 需求逐项核对

| ID | 核对点 | 结论 | 依据 |
| --- | --- | --- | --- |
| req-8 | `SortMaps` 同时接受 `func(T,T) bool` 与 `func(T,T) int`（对应 `function.Compare`），按键排序 | PASS | `sort.go:119-126` 校验 `function.Less \|\| function.Compare` 且非 nil；`mapSorter.less`（`sort.go:168-175`）取 `v.Index(i).Field(0)` 作比较对象（键 K），按 `out.Int() < 0` 或 `out.Bool()` 分支 |
| req-8/负零正 | 负=前键在前、零=相等保序、正=前键在后 | PASS | `less` 对 int 形式返回 `out.Int() < 0`；`sort` 用 `sort.SliceStable`（`sort.go:153`）保证零比较结果保持 MapKeys 相对顺序；`checkSort`（`sort.go:157-167`）int 分支仅当 `compare > 0` 才 panic |
| req-9 | 既有 `func(T,T) bool` 行为不回退 | PASS | bool 路径仍走 `out.Bool()`；`checkSort` bool 分支保持 `!less → panic "partial order detected"`（`sort.go:163-165`）；filter/展平逻辑未变 |
| req-10 | 零值稳定保序 | PASS | `sort.Slice(dst…)` → `sort.SliceStable(dst…)`（`sort.go:153`） |
| req-11 | map 展平为有序 `[]struct{K,V}`，key 不被改包/转换 | PASS | `sort.go:140-156` 仍用 `reflect.StructOf` 生成 `{K: KeyType, V: ElemType}`，`v.Field(0).Set(k)`、`v.Field(1).Set(src.MapIndex(k))` 原样存放键/值，无包装或类型转换 |
| req-11/cmp.Comparer+Equal | 展平后 `cmp.Comparer` 与键类型 `Equal` 方法仍可比较键 | PASS | 键以原类型存放于 `[]struct{K,V}` 的 K 字段，`cmp.Equal` 对 K 仍应用 `cmp.Comparer`/`Equal`；由 `TestOptions/SortMaps` 中 time.Time（`Time.Equal`）与 `cmp.Comparer(int)` 用例证明 |
| req-12 | 非法函数类型仍 panic | PASS | `function.IsType(Compare)` 要求 `func(T,T) int`（非变参、两入参同型、单出参 int），`func(T,T) float64`、`func(T) int`、nil 均被 `sort.go:121` 拒绝并 panic `invalid less function: %T` |
| req-5 | `function.Compare` 识别 `func(T,T) int` | PASS | `func.go` 新增 `intType`、`ttiFunc`、`Compare = ttiFunc`，`IsType` 新增 `ttiFunc` 分支（`func.go:64-70`） |

## 逻辑细节复核

- 校验条件 `!IsType(Less) && !IsType(Compare) || IsNil()` 按 `&&` 优先于 `||` 解析为 `(!Less && !Compare) || IsNil`，语义正确（非法类型或 nil 即 panic）。
- `mapSorter.compare` 返回 `int(fnc.Call(...)[0].Int())`，`checkSort` 用原始 int 返回值判断，避免把“相等（0）”误判为 partial order（与 req-12 的 int 形式一致）。
- `SortSlices` 的既有 `checkSort`（`sort.go:76-89`）对 int 形式复用 `less`（即 `compare < 0`）进行不可比检测，测试用例 `TestOptions/SortSlices#08`（不一致比较器）覆盖该分支。

## 结论

改动仅落在 3 个允许文件内，无越界改动；SortMaps/SortSlices 的 bool/int 双形式、按键排序、负/零/正语义、panic 校验与展平契约均符合需求。rule_review 通过。
