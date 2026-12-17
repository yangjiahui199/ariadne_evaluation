本轮完成。仅更新了 `cmp/cmpopts/sort.go` 中 `SortSlices` / `SortMaps` 的公开 GoDoc，未改动任何功能代码。

## 变更内容（仅文档）

**`SortSlices` GoDoc**
- 明确两种允许签名 `func(T, T) bool` 与 `func(T, T) int`，并说明其它签名（含 nil 函数）非法并 panic。
- 三路比较：负值表示 `x < y`，零表示相等，正值表示 `x > y`；非零值大小无意义，任意负/正值均可。
- 明确返回零时保持相对顺序（稳定排序），且不就地修改输入切片。
- 新增兼容例子：bool less 与 `strings.Compare` 两种写法。

**`SortMaps` GoDoc**
- 同样明确两种签名及非法签名 panic 的边界。
- 三路比较方向与幅度约定同 `SortSlices`。
- 保留展平后可由 `cmp.Comparer` / `K.Equal` 比较键的说明。
- 明确 map 键须形成全序：不同键 `x != y` 时比较必须非零。
- 新增兼容例子：bool less 与 `strings.Compare` 两种写法。

## 本地 review 结论
- 四种要求点均正确覆盖：
  1. 两种允许签名（bool / int）。
  2. 负值排序方向（负 → `x < y`）。
  3. 切片稳定性（返回零时保持相对顺序，稳定排序）。
  4. map 全序要求（不同键比较非零）。
- 附带记录了边界（非法签名/typed nil panic、切片不就地修改）与“任意负值”幅度约定，与验收信息一致。
- 例子类型自洽（均以 `string` 为例，`strings.Compare` 与 `func(string,string) bool` 匹配）。
- 仅文档改动，无行为变更，未新增功能、未改 `go.mod`。

## 测试结果

命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/google/go-cmp/cmp	0.779s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.023s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.117s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.004s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

补充：`gofmt -l` 无输出，`go vet` 对 `cmp/cmpopts` 与 `cmp/internal/function` 无告警。未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。