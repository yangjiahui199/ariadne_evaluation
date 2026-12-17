本轮完成。`SortMaps` 现已与 `SortSlices` 使用同一三路比较约定。

## 变更内容

**`cmp/cmpopts/sort.go`**
- `SortMaps` 现在同时接受 `func(T, T) bool` 与 `func(T, T) int`（三路比较，负值表示小于）。
- `mapSorter` 新增 `isCompare` 字段；`less` 方法对比较函数返回 `< 0` 视为“小于”，布尔路径不变。
- 校验逻辑与 `SortSlices` 对齐：`(!IsType(Less) && !IsType(Compare)) || vf.IsNil()`。
- 展平契约不变：仍输出 `[]struct{K, V}`，`sort`/`filter`/`checkSort` 逻辑未改动，因此 `cmp.Comparer` 或 `K.Equal` 仍可作用于展平后的 `K` 字段。
- 更新 doc 注释，说明三路比较形式及其对 map 键的总序要求（不同键比较必须非零）。

**`cmp/internal/function/func.go`**（上一轮已添加，本轮复用）
- 已有 `Compare = ttiFunc // func(T, T) int` 与 `intType`，`IsType` 已识别 `func(T, T) int`。

**`cmp/cmpopts/util_test.go`**
- `TestOptions` 新增两条 `SortMaps` 用例：
  - `SortMaps(strings.Compare)` 按键三路比较排序；
  - 三路比较 + `cmp.Comparer` 组合，验证展平后键仍可被 Comparer 比较。
- `TestPanic` 将原先「`SortMaps(strings.Compare)` 应 panic」的用例改为仍非法的 `func(x, y string) int64` 签名。

## 本地 review 结论
- `SortMaps` 的三路比较改动仅触及签名校验与 `less` 判定，`filter`/`sort`/`checkSort` 及展平结构均未变，符合“不改变 map 展平契约”。
- `checkSort` 复用 `ms.less`：对总序三路比较，相邻键严格递增（`compare < 0`），不会误报；对部分序（不同键比较为零）仍按既有语义 panic。
- 短路求值保持正确：未类型化 `nil` 不会触发 `IsNil` panic，typed nil func 仍正确 panic。
- 无需改 `go.mod`（未引入新依赖或 Go 1.21 特性）。

## 测试结果

命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/google/go-cmp/cmp	0.671s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.032s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.110s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.014s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

补充：`gofmt -l` 对三个改动文件无输出，`go vet` 对 `cmp/cmpopts` 与 `cmp/internal/function` 无告警。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。