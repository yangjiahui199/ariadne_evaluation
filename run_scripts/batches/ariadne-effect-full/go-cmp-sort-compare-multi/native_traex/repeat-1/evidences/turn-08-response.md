本轮为复核，未发现缺陷，因此未做任何代码或测试改动。

## 复核结论（逐项）

**改动与边界一致性**
- `cmp/internal/function/func.go` 新增 `Compare = ttiFunc // func(T, T) int`，`IsType` 精确匹配 `func(T,T) int`（两入参同型、单出参、出参精确为 `int`）。与 bool 形式（`Less`）无交集，判定无歧义。
- `cmp/cmpopts/sort.go` 两处校验 `(!IsType(Less) && !IsType(Compare)) || vf.IsNil()`：
  - 旧 `func(T,T) bool` 用户路径不变（`isCompare` 为 false，走 `out.Bool()`）。
  - 非法签名（如 `int64`、`func(int) bool`）与类型化 nil（bool/int）均 panic，未类型化 nil 因短路不会误触发 `IsNil` 的 reflect panic。
- `less` 对 int 形式仅判断 `out.Int() < 0`，与文档“非零值大小无意义、任意负/正值即可”一致。
- 切片用 `sort.SliceStable` 且先拷贝到 `dst`，与文档“返回零时保持相对顺序、不就地修改输入”一致。
- map 展平契约未变（仍为 `[]struct{K,V}`），`checkSort` 对相邻键要求严格小于，与文档“map 键须形成全序（不同键比较非零）”一致；`cmp.Comparer`/`K.Equal` 机制保留。

**回归测试一致性**
- `TestOptions`：覆盖 int 比较接受（`SortSlices(strings.Compare)`、按 `len` 稳定顺序；`SortMaps(strings.Compare)`、三路比较 + `cmp.Comparer`）。
- `TestPanic`：覆盖非法签名（`int64`、错误参数个数）与类型化 nil（bool 与 int）。
- `TestSortCompare`：定向回归，六条子用例分别验证两种选项接受 int 比较、接受旧 bool less、拒绝非法签名，且用 `-100`/`+100` 覆盖“任意负值”约定。
- `TestSortSlices`：验证不就地修改输入。
- 未跳过既有用例、未放松断言、未使用外部服务。

**说明一致性**
- `SortSlices`/`SortMaps` GoDoc 已正确描述两种允许签名、负值排序方向、切片稳定性、map 全序要求，并附 bool/int 两种兼容例子；与实现行为逐条对应。

## 本轮变更
无（仅复核）。

## 测试结果

命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/google/go-cmp/cmp	0.753s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.015s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.101s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.006s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

补充：`gofmt -l` 无输出，`go vet` 对 `cmp/cmpopts` 与 `cmp/internal/function` 无告警。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。