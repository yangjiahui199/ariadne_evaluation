本轮为累计交付复核，未发现缺陷，故未做任何新功能或改动。

## 允许范围核对

累计变更仅落在允许文件内：

| 文件 | 状态 |
|---|---|
| `cmp/cmpopts/sort.go` | 修改 |
| `cmp/cmpopts/util_test.go` | 修改 |
| `cmp/cmpopts/sort_test.go` | 新增 |
| `cmp/internal/function/func.go` | 修改 |

`go.mod` 未改动；`.trae/` 为初始即存在的未跟踪目录，与本次无关。

## 逐项一致性 review

**实现 ↔ 说明**
- `function.Compare`（`ttiFunc`）精确匹配 `func(T,T) int`：2 入参同型、1 出参且为 `int`，与 GoDoc「`func(T,T) int`」一致。
- `SortSlices`：`less` 对 int 用 `Int() < 0`（任意负值即小于，非严格 `-1`）；`equal` 用 `== 0`；`sort.SliceStable` + 拷贝切片 → 稳定且不改原输入。均与文档一致。
- `SortMaps`：`less` 同样 `Int() < 0`；`checkSort` 保持 `!less` 严格检查，键比较为零即 panic，落实「map 键全序」要求；展平契约 `map[K]V → []struct{K,V}` 未变。

**边界保护**
- 旧 `func(T,T) bool` 路径不变：bool 分支仍 `Bool()`；`sliceSorter.checkSort` 的 `!equal(...)` 与原 `less(i,j)||less(j,i)` 等价；`mapSorter` 逻辑未变。
- 非法签名（错误返回类型 `float64`、错误元数 `func(x int) int`）与类型化 nil（bool 与 int 两种）仍以原消息 `invalid less function` 拒绝。

**回归测试 ↔ 验收点**
- `TestSortCompare`（sort_test.go）：两选项 ×（接受 int 比较、接受旧 bool less、拒绝非法签名）+ 切片零比较稳定。
- `TestSortSlicesCompare`（util_test.go）：内部精确验证 int 排序、零比较稳定、输入不被原地修改。
- `TestOptions`/`TestPanic`：既有 bool 用例（含 NaN 非传递 panic）全部保留；新增 int 比较及部分序 panic 用例。

结论：实现、边界、回归测试与说明一致，无缺陷，本轮未新增改动。

## 验证命令与结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/go-cmp/cmp	0.596s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.024s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.103s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.024s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.004s
```

退出码：`0`（全部通过）。`gofmt -l` 对所有涉及文件无输出。

说明：`go vet ./...` 在未改动的基线文件 `cmp/internal/value/name_test.go`、`cmp/compare_test.go` 报既有告警（struct tag 语法、unkeyed fields），属本次范围外的基线现状；涉及本交付的 `go vet ./cmp/cmpopts/` 通过（退出码 `0`）。本轮仅按任务要求做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。