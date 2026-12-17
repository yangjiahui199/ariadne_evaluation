本轮完成。仅更新 `cmp/cmpopts/sort.go` 的公开 GoDoc，无功能变更。

## 实际变更（本轮）

**`SortSlices` GoDoc**
- 明确「comparison function」接受两种签名：`func(T,T) bool` 与 `func(T,T) int`。
- 明确 int 比较方向语义：负值（任意负值，不保证恰好 `-1`）= 排前、零 = 相等、正值（任意正值，不保证 `+1`）= 排后。
- 明确切片稳定性：零结果（或 bool less 双向不可比）保持相对顺序；且不改原输入。
- 新增兼容例子：同一排序用 `func(x,y int) bool { return x < y }` 与 `func(x,y int) int { return x - y }` 两种形式并列展示。

**`SortMaps` GoDoc**
- 同样明确两种签名与负值排序方向。
- 明确 map 键必须形成全序：不同键必须比较非零，两个不同键比较为零会被拒绝。
- 保留展平为 `[]struct{K,V}` 及 `cmp.Comparer`/`K.Equal` 比较键机制的说明。
- 新增同样两种形式的兼容例子。

## 本地 review

- 变更仅涉及 `sort.go` 注释块；函数实现、`sliceSorter`/`mapSorter` 及测试均未改动。
- 四种要求表述核对无误：两种签名、负值方向、切片稳定性、map 全序要求均正确且与实现一致（`less` 用 `Int() < 0`、`sort.SliceStable`、`mapSorter.checkSort` 的 `!less` 严格检查）。
- `gofmt -l` 无输出；`go vet ./cmp/cmpopts/` 退出码 `0`。

## 验证命令与结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/go-cmp/cmp	0.547s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.019s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.106s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.006s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.004s
```

退出码：`0`（全部通过）。

本轮到此结束，未执行模拟编译、部署、功能测试、AB 或 CD。