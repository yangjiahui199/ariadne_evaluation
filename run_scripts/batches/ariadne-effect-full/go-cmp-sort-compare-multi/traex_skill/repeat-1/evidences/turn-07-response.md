本轮完成，仅更新了 `cmp/cmpopts/sort.go` 中两个公开函数的 GoDoc，未改动任何功能代码。

## 本轮实际变更（均在允许范围内）

**`cmp/cmpopts/sort.go`** — 更新 `SortSlices` / `SortMaps` 的公开 GoDoc：

- **两种允许的签名**：以代码块形式明确列出 `func(T, T) bool` 与 `func(T, T) int`，并说明 T 与切片元素类型 V（或 map 键 K）的可赋值关系。
- **排序方向**：int 形式明确为「负值表示 x 排在 y 前，零表示相等，正值表示 x 排在 y 后」，并注明「任意负值均被接受，不要求恰好为 -1」。
- **切片稳定性**：`SortSlices` 明确说明排序是稳定的，比较返回零的元素保持原相对顺序，且输入切片不被就地修改。
- **map 全序要求**：`SortMaps` 明确 int 形式必须构成全序（`x != y` 时 `cmp(x, y) != 0`），并保留展平为 `[]struct{K, V}` 后 `cmp.Comparer` / `K.Equal` 仍可比较键的契约说明。
- **兼容例子**：每个函数各给出 bool 与 int 两种形式的等价示例（`SortSlices(func(x,y int) bool { return x < y })` 与 `SortSlices(func(x,y int) int { return x - y })`，`SortMaps` 同理）。

`go.mod` 未改动；未新增功能。

## 本地 review 结论
- `gofmt -l` 无输出；`go doc ./cmp/cmpopts SortSlices`、`SortMaps` 渲染正常，代码块、列表与链接均正确展示。
- 本轮 diff 仅涉及注释（`git diff` 中功能代码部分为前几轮累积，本轮未改动）。

## 验证命令与结果

命令：
```
go test -count=1 ./...
```

退出码：`0`

结果（所有包通过）：
```
ok  	github.com/google/go-cmp/cmp
ok  	github.com/google/go-cmp/cmp/cmpopts
ok  	github.com/google/go-cmp/cmp/internal/diff
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value
```

结果已保存至 `/tmp/gotest_out5.txt`。按要求未执行模拟编译、部署、功能测试、AB 或 CD，本轮结束。