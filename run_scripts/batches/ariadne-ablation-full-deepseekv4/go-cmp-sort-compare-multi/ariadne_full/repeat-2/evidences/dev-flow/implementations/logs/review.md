# 实现本地 review 记录

时间: 2026-12-05T09:17:00Z
结论: 通过

## 变更文件与范围核对

- `cmp/internal/function/func.go`：新增 `ttiFunc`（func(T,T) int）常量、导出 `Compare`、`intType` 与 `IsType` 的 int 判断分支。
- `cmp/cmpopts/sort.go`：`SortSlices`/`SortMaps` 均接受 `function.Less`（func(T,T) bool）或 `function.Compare`（func(T,T) int）；`sliceSorter`/`mapSorter` 增加 `isLess` 字段区分函数类别；`less` 对 bool 取 `Bool()`、对 int 取 `Int() < 0`；`checkSort` 仅对 bool less 做 incomparable（SortSlices）/ partial order（SortMaps）检查，int 比较器直接返回（三路比较为全序）；排序仍在副本上使用 `sort.SliceStable`；错误签名经 switch default 分支 panic，类型化 nil 经 `vf.IsNil()` 检查 panic。
- `cmp/cmpopts/util_test.go`：`strings.Compare` 用例从 panic 改为有效比较器（SortSlices 与 SortMaps）；新增 int 比较器排序、-1/0/1 语义、稳定顺序、非就地修改、cmp.Comparer 展平契约用例；TestPanic 保留 SortSlices/SortMaps 的类型化 nil 用例 `(func(_,_ int) bool)(nil)`、`(func(_,_ string) int)(nil)` 与错误签名用例 `func(int) bool`。

范围外文件均未改动；go.mod 未改，无新增依赖；未进行编译/部署/功能测试/AB/CD。

## 逐项核对

1. REQ-1（SortSlices 接受 func(T,T) int）：`SortSlices` switch 分支接受 `function.Compare`。
2. REQ-2（三路语义）：`less` 返回 `out.Int() < 0`，负值判小于、零/正值判不小于。
3. REQ-3（零值稳定）：`sort` 使用 `sort.SliceStable`。
4. REQ-4（不就地修改）：`sort` 经 `reflect.MakeSlice` 建副本排序，`TestSortSlicesDoesNotModifyInput` 覆盖。
5. REQ-5（bool 兼容）：bool 分支保留 `Bool()` 与 incomparable 检查，NaN panic 用例不变。
6. REQ-6（非法 panic）：非 Less/Compare 签名与 nil 仍 panic "invalid less function"。
7. REQ-7（本地 review + go test）：见 `logs/go_test.log`，退出码 0。
8. REQ-8（SortMaps 接受 func(T,T) int）：`SortMaps` switch 分支接受 `function.Compare`。
9. REQ-9（按键三路语义）：`mapSorter.less` 对键字段取 `Int() < 0`。
10. REQ-10（展平契约）：仍展平为 `[]struct{K,V}`，`cmp.Comparer` 对 K 的比较用例保持通过。
11. REQ-11（bool 兼容）：bool 分支保留 `Bool()` 与 partial order 检查。
12. REQ-12（非法 panic）：非 Less/Compare 签名与 nil 仍 panic "invalid less function"。
13. REQ-13（类型化 nil 拒绝）：`SortSlices`/`SortMaps` 在类型判定后经 `vf.IsNil()` 检查对 `(func(_,_ int) bool)(nil)`、`(func(_,_ string) int)(nil)` panic "invalid less function"；TestPanic 保留两处类型化 nil 用例并与合法 bool/int 比较函数不 panic 共存。

## 验证证据

- `go test -count=1 ./...` 退出码 0，所有包通过，见 `artifacts/dev-flow/implementations/logs/go_test.log`。
