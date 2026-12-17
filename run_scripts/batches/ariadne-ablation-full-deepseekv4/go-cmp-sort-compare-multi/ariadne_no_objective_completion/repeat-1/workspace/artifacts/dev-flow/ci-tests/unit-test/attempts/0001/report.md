# Unit Test Report — attempt 0001

- status: passed
- source_snapshot: 5b946a92cf47844e12f9cc39a248a0a03ad83248c80813350229bd3b495ead69
- test_snapshot: 5b946a92cf47844e12f9cc39a248a0a03ad83248c80813350229bd3b495ead69
- test_snapshot_generated_at: 2026-12-05T07:53:15Z

## 执行的命令与退出码

| 命令 | 退出码 |
| --- | --- |
| `go test -count=1 ./...` | 0 |
| `go test -count=1 -cover ./...` | 0 |
| `go test -count=1 -run TestSortSlicesThreeWay -v ./cmp/cmpopts/` | 0 |

## go test -count=1 ./... 结果

```
ok  	github.com/google/go-cmp/cmp	0.718s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.017s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.121s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.017s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.004s
```

## 覆盖率（真实测量，statement）

```
github.com/google/go-cmp/cmp              93.6% of statements
github.com/google/go-cmp/cmp/cmpopts      96.1% of statements
github.com/google/go-cmp/cmp/internal/diff    93.2% of statements
github.com/google/go-cmp/cmp/internal/function 48.6% of statements
github.com/google/go-cmp/cmp/internal/value 90.1% of statements
```

注：plan.json 未给定覆盖率阈值，故仅报告真实覆盖率，不设达标判定。业务范围包（cmp/cmpopts=96.1%、cmp/internal/function=48.6%）均真实执行且通过。

## 三路比较专项用例

```
=== RUN   TestSortSlicesThreeWay
--- PASS: TestSortSlicesThreeWay (0.00s)
PASS
ok  	github.com/google/go-cmp/cmp/cmpopts	0.005s
```

## 原始证据

- 命令原始输出：`go_test_output.txt`（`go test -count=1 ./...`）
- 覆盖率原始输出：`go_test_cover_output.txt`（`go test -count=1 -cover ./...`）
