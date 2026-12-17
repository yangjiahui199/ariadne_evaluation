# 规则 review 报告（rule_review，attempt 0003）

- 结论：**通过（passed）**
- 基线快照：`bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`（固定原始基线，未变）
- 当前 review 快照：`463d1e70415ec5dcd992a04404040038e9d58d0e64ea26420bb00aebef9c1c1f`
- review 快照生成时间：`2026-12-05T10:15:54Z`
- 源码快照：`c1711f48997ae01519a0168d42c027d5f5a8e2e624b3cd0c3b757107371217d3`
- 测试快照：`c4f0b718c11a9e2c0ffe6535c7b119b6716001335243029514555b970d9263bc`

## 范围核对（相对固定基线）

对 review 范围（`paths: ["."]`，`exclude: ["artifacts"]`）用 `dev_sim snapshot --manifest` 与固定基线逐文件比对（117 个条目）：

| 类别 | 结果 |
| --- | --- |
| modified | `cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go` |
| added | 无 |
| removed | 无 |
| go.mod / go.sum | 未改动 |

变更文件全部落在计划允许范围（`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`）内，无越界改动、无新增/删除业务文件、无依赖变更。

## 逐项规则检查

- **允许目录/文件**：仅上述 3 个文件变更，符合 `scope.allowed_files`。
- **禁止文件**：未触碰 `.github/workflows`、`go.mod`、`go.sum` 或其他非允许文件。
- **本轮纪律**：未新增功能，未改动受评源码/测试/文档之外的内容（GoDoc 说明属上一轮已审核交付，本轮未再改动）；仅执行验证。
- **类型识别**：`function.Compare = ttiFunc`，`IsType` 对 `func(T,T) int` 要求 `In(0)==In(1)` 且 `Out(0)` 为精确 `int`（`intType = reflect.TypeOf(int(0))`）；`Less` 仍为 `func(T,T) bool`，识别不变。
- **三路语义**：`sliceSorter.less` / `mapSorter.less` 以 `out.Int() < 0` 判定“小于”，接受任意负值；bool 路径保留 `out.Bool()`。
- **稳定排序**：`sliceSorter.sort` 与 `mapSorter.sort` 均使用 `sort.SliceStable`。
- **全序/部分序**：`checkSort` 对 int 比较器（非 `isLess`）跳过校验（三路比较视为全序）；bool 比较器保留原 incomparable/partial order 检查。
- **非法签名与类型化 nil**：`switch` 默认分支 panic `invalid less function`；`vf.IsNil()` 拒绝类型化 nil，panic `invalid less function`。
- **不就地修改**：`sliceSorter.sort` 在 `reflect.MakeSlice` 副本上排序，原切片不变。

## 静态检查

- `gofmt -l cmp/cmpopts/sort.go cmp/internal/function/func.go cmp/cmpopts/util_test.go`：无输出（格式正确），退出码 0。
- `go vet ./cmp/cmpopts/ ./cmp/internal/function/`：退出码 0，无告警。

## 结论

未发现规则违规；当前候选与已审核通过的最新候选一致，仅允许文件变更，规则门禁通过。
