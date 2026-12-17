# Unit Test — attempt 0005（回退后纯 GoDoc 变更快照）

## 结论：passed（测试层面）

- 命令：`go test -count=1 ./...`
- 退出码：`0`

## 完整命令文本

```
go test -count=1 ./...
```

## 完整测试输出（含退出码 0）

```
ok  	github.com/google/go-cmp/cmp	0.887s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.021s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.117s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.005s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s
```

原始输出见 `go_test_all.log`；`-v` 全量输出见 `go_test_verbose.log`（退出码 0）。

## 覆盖率（`go test -count=1 -cover ./...`，退出码 0）

```
ok  	github.com/google/go-cmp/cmp	0.728s	coverage: 93.6% of statements
ok  	github.com/google/go-cmp/cmp/cmpopts	0.015s	coverage: 96.0% of statements
ok  	github.com/google/go-cmp/cmp/internal/diff	0.109s	coverage: 93.2% of statements
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.007s	coverage: 51.5% of statements
	github.com/google/go-cmp/cmp/internal/testprotos		coverage: 0.0% of statements
	github.com/google/go-cmp/cmp/internal/teststructs		coverage: 0.0% of statements
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.005s	coverage: 89.4% of statements
```

修改文件 `cmp/cmpopts/sort.go` 各函数覆盖率均为 100.0%（`SortSlices`/`filter`/`sort`/`checkSort`/`less`、`SortMaps`/`filter`/`sort`/`checkSort`/`less`）；全仓语句覆盖率 88.9%（`-coverprofile` 原始文件见 `coverage.out`）。

## 说明

回退后 `util_test.go` 恢复基线（无三路比较新增用例），`go test -count=1 ./...` 运行的是既有基线回归测试，全部通过。该通过仅证明回退后代码可编译且既有测试通过，**不证明** GoDoc 中 `func(T,T) int` 支持等说明的准确性（见 rule-review attempt 0005：入口对 `func(T,T) int` 仍 panic，GoDoc 与之不一致）。
