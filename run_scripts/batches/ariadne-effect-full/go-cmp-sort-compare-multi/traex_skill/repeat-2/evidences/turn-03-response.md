本轮完成。变更与验证如下。

## 实际变更（本轮）

**`cmp/cmpopts/sort.go` — `SortMaps`**
- 文档更新：`SortMaps` 现接受 `func(T,T) bool` 或 `func(T,T) int`；对 int 比较函数约定为负值=小于、零=相等、正值=大于，并要求全序（不同键必须比较非零，保证展平切片顺序唯一）。
- `SortMaps` 校验逻辑与 `SortSlices` 对齐：`Less` 或 `Compare` 任一匹配即可，`mapSorter` 新增 `isLess` 字段。
- `mapSorter.less` 按 `isLess` 分流：bool 返回 `Bool()`，int 返回 `Int() < 0`。
- `sort`/`checkSort`/`filter` 逻辑保持不变：仍按 `K` 字段排序，展平契约（`map[K]V` → `[]struct{K,V}`）不变；`checkSort` 仍以 `!less` 强制严格全序，int 比较出现零值（键相等）会按既有路径触发 `partial order detected`。

**`cmp/cmpopts/util_test.go`**
- `TestPanic`：`SortMaps(strings.Compare)` 改为合法（不 panic）；新增 `func(string,string) float64` 非法签名用例（`SortMaps` 与 `SortSlices` 各一）。
- `TestOptions` 新增 3 个 `SortMaps` int 比较用例：按键排序相等、int 比较 + `cmp.Comparer` 验证键仍可被后续 Comparer 比较、部分序 int 比较 panic。

`cmp/internal/function/func.go` 的 `Compare`（`func(T,T) int`）类型为上一轮已加入，本轮无需改动。

## 本地 review

- `mapSorter.less` 与 `sliceSorter.less` 的 int 分支均按 `Int() < 0` 判小于；`mapSorter.checkSort` 保持 `!less` 严格检查，对 int 比较函数在键比较为零时同样触发 panic，符合 SortMaps 的“全序”契约。
- 展平逻辑、`cmp.Comparer` 键比较机制、`sort.Slice`（全序下无稳定性差异）均未改变。
- `gofmt -l` 无输出（格式已对齐）。

## 验证命令与结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/go-cmp/cmp	0.533s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.027s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.103s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.011s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

退出码：`0`（全部通过）。

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。