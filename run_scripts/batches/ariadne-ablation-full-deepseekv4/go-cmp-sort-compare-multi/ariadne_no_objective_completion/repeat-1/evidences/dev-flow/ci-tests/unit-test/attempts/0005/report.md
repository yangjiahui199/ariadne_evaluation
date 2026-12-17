# Unit Test Report — attempt 0005

- status: passed
- source_snapshot: 03cddac270520fbec2fb6dd82fa1c9cf0e0adebb45ed136aeddfa5cdb0a36463
- test_snapshot: 03cddac270520fbec2fb6dd82fa1c9cf0e0adebb45ed136aeddfa5cdb0a36463
- test_snapshot_generated_at: 2026-12-05T10:17:20Z

## 执行的命令与退出码

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go test -count=1 -cover ./...` | 0 |
| `go test -count=1 -run 'TestSortSlicesThreeWay|TestSortMapsThreeWay' -v ./cmp/cmpopts/` | 0 |
| `go test -count=1 -run 'TestOptions|TestPanic' -v ./cmp/cmpopts/` | 0 |

## go test -count=1 ./... 结果

```
ok  	github.com/google/go-cmp/cmp	0.643s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.023s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.109s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.016s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.012s
```

## 覆盖率（真实测量，statement，`go test -count=1 -cover ./...`）

```
github.com/google/go-cmp/cmp              93.6% of statements
github.com/google/go-cmp/cmp/cmpopts      96.2% of statements
github.com/google/go-cmp/cmp/internal/diff    93.2% of statements
github.com/google/go-cmp/cmp/internal/function 48.6% of statements
github.com/google/go-cmp/cmp/internal/value 89.4% of statements
```

注：plan.json 未给定覆盖率阈值，故仅报告真实覆盖率，不设达标判定。业务范围包（cmp/cmpopts=96.2%、cmp/internal/function=48.6%）均真实执行且通过。

## 回归覆盖核验（verbose 输出）

### 三路比较专项用例

```
=== RUN   TestSortSlicesThreeWay
--- PASS: TestSortSlicesThreeWay (0.00s)
=== RUN   TestSortMapsThreeWay
--- PASS: TestSortMapsThreeWay (0.00s)
PASS
ok  	github.com/google/go-cmp/cmp/cmpopts	0.023s
```

### TestOptions（SortSlices / SortMaps 既有 bool 用例 + 新增 int 用例）

`TestOptions/SortSlices#00..#07` 与 `TestOptions/SortMaps#00..#09`、`TestOptions/SortMaps+Comparer` 全部 RUN 且 PASS（`go test -count=1 -run 'TestOptions|TestPanic' -v ./cmp/cmpopts/` 整体 `PASS`），证明旧 `func(T,T) bool` 调用方行为不变、新增 `func(T,T) int` 用例通过、`cmp.Comparer` 键比较机制保持。

### TestPanic（非法签名与类型化 nil 仍被拒）

`TestPanic/SortSlices#01..#04` 与 `TestPanic/SortMaps#01..#04` 全部 RUN 且 PASS：

- `#00`: `strings.Compare`（`func(string,string) int`）→ 合法，不 panic。
- `#01`: `func(x int) int`（错误签名）→ panic `invalid less function`。
- `#02`: `func(x,y int) string`（错误签名）→ panic `invalid less function`。
- `#03`: `(func(_,_ int) bool)(nil)`（类型化 nil）→ panic `invalid less function`。
- `#04`: `(func(_,_ int) int)(nil)`（类型化 nil）→ panic `invalid less function`。

`TestPanic` 整体 `PASS`。

## 结论

`go test -count=1 ./...` 退出码 0，全部包通过；新增回归覆盖 SortSlices/SortMaps 的 int 三路比较，旧 `func(T,T) bool` 调用方行为不变，非法签名与类型化 nil 函数仍被拒。unit_test: **passed**。
