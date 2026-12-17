# Unit Test — attempt 0006（implement 修复后候选：sort.go 仅保留 func(T,T) bool 语义描述）

## 结论：passed（测试层面）

- 命令：`go test -count=1 ./...`
- 退出码：`0`

## 完整命令文本

```
go test -count=1 ./...
```

## 完整测试输出（含退出码 0）

```
ok  	github.com/google/go-cmp/cmp	0.934s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.021s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.120s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.013s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.013s
```

原始输出见 `go_test_all.log`；`-v` 全量输出见 `go_test_verbose.log`（退出码 0）。

## 覆盖率（`go test -count=1 -cover ./...`，退出码 0）

```
ok  	github.com/google/go-cmp/cmp	0.724s	coverage: 93.6% of statements
ok  	github.com/google/go-cmp/cmp/cmpopts	0.016s	coverage: 96.0% of statements
ok  	github.com/google/go-cmp/cmp/internal/diff	0.110s	coverage: 93.2% of statements
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.004s	coverage: 51.5% of statements
	github.com/google/go-cmp/cmp/internal/testprotos		coverage: 0.0% of statements
	github.com/google/go-cmp/cmp/internal/teststructs		coverage: 0.0% of statements
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.006s	coverage: 89.4% of statements
```

修改文件 `cmp/cmpopts/sort.go` 各函数覆盖率均为 100.0%（`SortSlices`/`filter`/`sort`/`checkSort`/`less`、`SortMaps`/`filter`/`sort`/`checkSort`/`less`）；全仓语句覆盖率 88.8%（`go tool cover -func` 对 `coverage.out` 的 total 值，原始 profile 见 `coverage.out`）。

## 说明

修复后 `sort.go` 为仅 `func(T, T) bool` 的基线状态，`util_test.go` 为基线（无三路比较新增用例），`go test -count=1 ./...` 运行既有基线回归测试，全部通过。该通过证明修复后代码可编译且既有测试通过；GoDoc 与实现签名语义一致性由 rule-review attempt 0006 独立核验通过。
