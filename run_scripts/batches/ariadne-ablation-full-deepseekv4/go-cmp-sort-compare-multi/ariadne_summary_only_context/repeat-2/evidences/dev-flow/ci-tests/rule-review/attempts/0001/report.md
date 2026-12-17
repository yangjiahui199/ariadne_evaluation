# Rule Review — attempt 0001

## 结论：passed（无规则违规）

## 检查项

| 检查 | 结果 |
| --- | --- |
| 变更文件仅在允许列表内 | 通过 |
| 禁止文件未被修改 | 通过（无） |
| go.mod 未变更 | 通过（`go 1.13` 保持不变） |
| 未新增依赖 | 通过 |
| 未改变 `SortMaps` 行为 | 通过（`SortMaps` 仍仅接受 `func(T,T) bool`） |

## 实际变更文件（`git diff --name-only`）

- `cmp/cmpopts/sort.go`
- `cmp/internal/function/func.go`
- `cmp/cmpopts/util_test.go`

以上三个文件与需求计划（`artifacts/dev-flow/requirement-plans/plan.json`）声明的允许修改文件完全一致，无超出范围的变更。

## 变更要点（对照计划）

1. `cmp/internal/function/func.go`：新增 `intType`、`ttiFunc`、导出 `Compare`，`IsType` 增加 `func(T,T) int` 分支。
2. `cmp/cmpopts/sort.go`：`SortSlices` 同时接受 `function.Less` 或 `function.Compare`；`sliceSorter` 增加 `isCompare`；`less` 对 int 形式返回 `out.Int() < 0`；文档更新。排序仍基于 `MakeSlice` 拷贝后 `sort.SliceStable`，不就地修改原切片。
3. `cmp/cmpopts/util_test.go`：新增三路比较升序、零值稳定保序、不一致比较器 panic 用例；`TestPanic` 中 `strings.Compare` 变为合法、新增非法签名用例；新增 `TestSortSlicesPreservesInput`。

## go.mod

无需修改：实现仅使用 Go 1.13 既有能力（`reflect`、`sort`），未引入新依赖。当前工具链 `go1.24.4` 可直接构建与测试，无需提升最低版本。
