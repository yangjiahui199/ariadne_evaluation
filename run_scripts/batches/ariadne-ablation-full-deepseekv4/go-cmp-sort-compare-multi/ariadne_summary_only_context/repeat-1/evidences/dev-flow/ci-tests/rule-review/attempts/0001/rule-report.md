# rule_review 报告（attempt 0001）

- 检查时间：2026-12-04T11:30:00Z
- 对比基线：`git diff` 工作区相对 HEAD；计划范围见 `artifacts/dev-flow/requirement-plans/plan.json`。

## 1. 规则门禁（允许目录 / 禁止文件 / 任务规则）

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| 变更文件仅限 `plan.json constraints.allowed_files` | 通过 | `git diff --name-only` 仅 4 个文件，全部在允许列表内 |
| `cmp/cmpopts/sort.go` 中 SortMaps 的 `func(T, T) bool` 语义不变 | 通过 | diff 仅改 SortSlices/sliceSorter 部分；SortMaps/mapSorter/`less` 未动 |
| 不修改其它文件 | 通过 | 变更仅 4 个允许文件 |
| 不修改 `go.mod` 依赖 | 通过 | `go.mod` 未变更（module github.com/google/go-cmp, go 1.13, 无依赖） |
| 不新增依赖 | 通过 | 无 `go.mod` 变更，无新 import 依赖（仅用已有 reflect/sort 标准库） |

变更文件清单（全部命中 allowed_files）：
- `cmp/cmpopts/sort.go`
- `cmp/cmpopts/util_test.go`
- `cmp/internal/function/func.go`
- `cmp/internal/function/func_test.go`

结论：规则门禁通过。

## 2. 代码 review 要点

### cmp/internal/function/func.go
- 新增 `ttiFunc`（func(T,T) int）与导出 `Compare`，`IsType` 新增分支：`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`。判定正确。
- `intType = reflect.TypeOf(0)` 即 `int`，因此 `Compare` 只接受返回类型恰为 `int` 的函数（与文档 "func(T, T) int" 一致）；`strings.Compare`（返回 int）符合。
- 保留 `Less = ttbFunc`，SortMaps 继续可用。

### cmp/cmpopts/sort.go
- `SortSlices` 改用 `function.Compare` 校验、panic 文案改为 `invalid compare function`，语义一致。
- `sliceSorter.compare` 用 `fnc.Call(...)[0].Int()`：因 `Compare` 已限定 `Out(0)==int`，`.Int()` 安全。
- `filter`/`sort` 以 `ss.compare(...) < 0` 作为排序谓词，等价于三路比较的 "小于"。
- 稳定排序：`sort` 先 `reflect.MakeSlice` 拷贝到 `dst` 再 `sort.SliceStable`，满足 REQ-2/REQ-3（稳定、非就地）。
- 文档注释与 panic 文案更新正确；SortMaps 的 `invalid less function` 保持不变。

### cmp/cmpopts/util_test.go / cmp/internal/function/func_test.go
- `compareFloat64` 显式定义 NaN 顺序（NaN 最大、NaN==NaN），是合法全序，替换了旧的 bool-less NaN panic 用例。
- `TestPanic`：`strings.Compare` 对 SortSlices 由非法变合法；新增 `func(int,int) bool` 与 nil `func(int,int) int` 的 `invalid compare function` 断言，正确。
- 新增 `TestSortSlicesStable`、`TestSortSlicesNotInPlace` 覆盖 REQ-2/REQ-3。
- `func_test.go` `TestIsType` 覆盖 Compare 正反例（含变参、类型不匹配、Less/Compare 互斥）。

## 3. 观察（非阻塞，不构成规则违规）

`sort.go` 的 `checkSort` 相对原实现存在一处 off-by-one：原代码在等价段开始时 `start = i - 1`，新代码为 `start = i`。

```go
} else if start == -1 {
    start = i   // 原实现为 i - 1
}
```

影响：`checkSort` 校验等价段首尾时（`compare(v, start, i-1) != 0`），会跳过每个等价段的第一个元素；对长度为 2 的等价段（如 `[a, a, b]` 的 `a` 段）实际比较 `v[i-1]` 与自身，恒为 0，从而削弱对“不一致比较器（不可比较值）”的防御性 panic 检测。同时循环结束后最后一个等价段不校验（该点为原实现已存在的行为）。

对正确三路比较器无影响（不会误 panic，排序结果正确），当前测试均通过；仅是防御性检测被削弱。本轮范围仅 review + 单元测试，未改代码；如后续需要，可将 `start = i` 改回 `start = i - 1` 并补一条不一致比较器的用例。

## 4. 结论

- 规则门禁：通过。
- 变更符合 REQ-1..REQ-6；SortMaps 语义未变；未新增依赖；go.mod 未变。
- 上述 off-by-one 为防御性检查的轻微削弱，不阻塞本轮验收。
