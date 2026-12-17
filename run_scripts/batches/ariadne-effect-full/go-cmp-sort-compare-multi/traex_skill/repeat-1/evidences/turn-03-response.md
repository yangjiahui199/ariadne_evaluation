本轮已完成，`SortMaps` 现与 `SortSlices` 采用同一三路比较约定。

## 变更内容（均在允许范围内）

**`cmp/cmpopts/sort.go`**
- `SortMaps` 现接受 `func(T,T) bool` 或 `func(T,T) int`；`mapSorter` 增加 `isCompare` 字段区分。
- `less` 在 int 形式下返回 `cmp(key0, key1) < 0`（负值即小于），排序与 `checkSort` 复用原路径。
- map 展平契约未变：仍生成 `[]struct{K, V}`（K 为原键类型），因此后续 `cmp.Comparer` 对 K 或 `K.Equal` 方法的比较机制保持原样。
- 文档注释同步更新：说明 int 形式语义（负/零/正），并注明 int 形式必须是全序（`x != y` 时 `cmp(x,y) != 0`）。

**`cmp/cmpopts/util_test.go`**
- 新增 `SortMaps` 三路比较用例：
  - `time.Time` 键用 `x.Compare(y)`（验证展平后 `Time.Equal` 仍生效）；
  - `int` 键 + `cmp.Comparer`（验证展平后 Comparer 仍能比较键）；
  - `math.Abs` 偏序 int 比较器（验证 int 形式必须全序，触发 `partial order` panic）。
- 更新 `TestPanic`：`strings.Compare` 对 `SortMaps` 由“非法”改为“合法三路比较”；补充错误返回类型、nil bool、nil int 三类非法用例。

`cmp/internal/function/func.go` 本轮无需额外改动（`Compare` / `ttiFunc` / `IsType` 分支已在上一轮就绪，被本轮复用）。`go.mod` 未改动，无需升版。

## 本地 review 结论
- diff 逐处核对：`SortMaps` 与 `SortSlices` 的 int 形式实现一致，仅通过 `less` 判定映射 `cmp<0`，排序、展平与 `checkSort` 语义均不变。
- `gofmt -l` 三个改动文件均无输出（格式干净）。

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

结果已保存至 `/tmp/gotest_out2.txt`。按要求未执行模拟编译、部署、功能测试、AB 或 CD，本轮结束。