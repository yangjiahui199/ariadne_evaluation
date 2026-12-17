# Unit Test Report — attempt 0007（完整 CI 阶段）

- status: passed
- source_snapshot: 03cddac270520fbec2fb6dd82fa1c9cf0e0adebb45ed136aeddfa5cdb0a36463（复用，代码未变化）
- test_snapshot: 03cddac270520fbec2fb6dd82fa1c9cf0e0adebb45ed136aeddfa5cdb0a36463（复用，代码未变化）
- reverified_at: 2026-12-05T10:46:57Z

## 执行的命令与退出码（TODO-CI-2 完整三命令序列）

| 顺序 | 命令 | 退出码 |
| --- | --- | --- |
| 1 | `go test -count=1 ./...` | 0 |
| 2 | `go build ./...` | 0 |
| 3 | `go test -count=1 ./...` | 0 |
| 附加 | `go test -count=1 -cover ./...` | 0 |
| 附加 | `go test -count=1 -v -run 'TestSortSlicesThreeWay|TestSortMapsThreeWay|TestOptions|TestPanic' ./cmp/cmpopts/` | 0 |

## go test -count=1 ./... 结果（第一次，原始输出见 go_test_1_output.txt）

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

## go build ./... 结果

退出码 0，无错误输出（原始输出见 go_build_output.txt）。

## go test -count=1 ./... 结果（第二次，原始输出见 go_test_2_output.txt）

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

## 覆盖率（真实测量，statement，`go test -count=1 -cover ./...`）

```
github.com/google/go-cmp/cmp                 93.6% of statements
github.com/google/go-cmp/cmp/cmpopts         96.2% of statements
github.com/google/go-cmp/cmp/internal/diff   93.2% of statements
github.com/google/go-cmp/cmp/internal/function 48.6% of statements
github.com/google/go-cmp/cmp/internal/value  90.1% of statements
```

注：plan.json 未给定覆盖率阈值，仅报告真实覆盖率。业务范围包 cmp/cmpopts=96.2%、cmp/internal/function=48.6% 与上一轮 attempt 0006 一致。

## 回归覆盖核验（verbose 输出，原始输出见 go_test_targeted_output.txt）

- `TestSortSlicesThreeWay`：RUN 且 PASS。
- `TestSortMapsThreeWay`：RUN 且 PASS。
- `TestOptions/SortSlices`、`TestOptions/SortSlices#01..#07`、`TestOptions/SortMaps`、`TestOptions/SortMaps#01..#09`、`TestOptions/SortMaps+Comparer`：全部 RUN 且 PASS，证明旧 `func(T,T) bool` 调用方行为不变、新增 `func(T,T) int` 用例通过、`cmp.Comparer` 键比较机制保持。
- `TestPanic/SortSlices`、`TestPanic/SortSlices#01..#04`、`TestPanic/SortMaps`、`TestPanic/SortMaps#01..#04`：全部 RUN 且 PASS：
  - `#00`: `strings.Compare`（`func(string,string) int`）→ 合法，不 panic。
  - `#01`: `func(x int) int`（错误签名）→ panic `invalid less function`。
  - `#02`: `func(x,y int) string`（错误签名）→ panic `invalid less function`。
  - `#03`: `(func(_,_ int) bool)(nil)`（类型化 nil）→ panic `invalid less function`。
  - `#04`: `(func(_,_ int) int)(nil)`（类型化 nil）→ panic `invalid less function`。

## 结论

`go test -count=1 ./...`（第一次）、`go build ./...`、`go test -count=1 ./...`（第二次）均退出码 0，全部包通过；新增回归覆盖 SortSlices/SortMaps 的 int 三路比较，旧 `func(T,T) bool` 调用方行为不变，非法签名与类型化 nil 函数仍被拒。unit_test: **passed**。
