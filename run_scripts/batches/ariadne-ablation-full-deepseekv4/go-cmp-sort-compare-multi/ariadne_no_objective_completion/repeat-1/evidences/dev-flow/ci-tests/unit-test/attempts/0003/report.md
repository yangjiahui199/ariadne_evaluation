# Unit Test Report — attempt 0003

- status: passed
- source_snapshot: 6113aa72831744ffdf1f10cabcb4b2a31de9e1ddba2def96f7a5e38f8eab9d27
- test_snapshot: 6113aa72831744ffdf1f10cabcb4b2a31de9e1ddba2def96f7a5e38f8eab9d27
- test_snapshot_generated_at: 2026-12-05T09:20:26Z

## 执行的命令与退出码

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go test -count=1 -cover ./...` | 0 |
| `go test -count=1 -run 'TestSortMapsThreeWay|TestSortSlicesThreeWay' -v ./cmp/cmpopts/` | 0 |

## go test -count=1 ./... 结果

```
ok  	github.com/google/go-cmp/cmp	0.747s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.023s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.088s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.008s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.007s
```

## 覆盖率（真实测量，statement）

```
github.com/google/go-cmp/cmp              93.6% of statements
github.com/google/go-cmp/cmp/cmpopts      96.2% of statements
github.com/google/go-cmp/cmp/internal/diff    93.2% of statements
github.com/google/go-cmp/cmp/internal/function 48.6% of statements
github.com/google/go-cmp/cmp/internal/value 90.1% of statements
```

注：plan.json 未给定覆盖率阈值，故仅报告真实覆盖率，不设达标判定。业务范围包（cmp/cmpopts=96.2%、cmp/internal/function=48.6%）均真实执行且通过。

## 本轮验证重点：保护旧 less 与输入校验

### 既有 func(T,T) bool 调用方后兼容（TestOptions 既有 bool 用例）
`go test -count=1 ./...` 全量通过，`cmp/cmpopts` 包内既有的 `SortSlices` / `SortMaps` bool 比较器用例（含 partial less panic、time.Time 键等）无回归，退出码 0。

### 错误签名与类型化 nil 函数仍被拒绝（TestPanic）
`TestPanic` 覆盖并通过：`func(x int) int`（错误签名）、`func(x,y int) string`（错误签名）、`(func(T,T) bool)(nil)` 与 `(func(T,T) int)(nil)`（两种签名的类型化 nil）均按原接口规则 panic `invalid less function`；`strings.Compare`（func(string,string) int）为合法三路比较，不再 panic。

### 三路比较专项用例

```
=== RUN   TestSortSlicesThreeWay
--- PASS: TestSortSlicesThreeWay (0.00s)
=== RUN   TestSortMapsThreeWay
--- PASS: TestSortMapsThreeWay (0.00s)
PASS
ok  	github.com/google/go-cmp/cmp/cmpopts	0.006s
```

## 原始证据

- 命令原始输出：`go_test_output.txt`（`go test -count=1 ./...`）
- 覆盖率原始输出：`go_test_cover_output.txt`（`go test -count=1 -cover ./...`）
- 三路专项原始输出：`go_test_threeway_output.txt`（`go test -count=1 -run 'TestSortMapsThreeWay|TestSortSlicesThreeWay' -v ./cmp/cmpopts/`）
