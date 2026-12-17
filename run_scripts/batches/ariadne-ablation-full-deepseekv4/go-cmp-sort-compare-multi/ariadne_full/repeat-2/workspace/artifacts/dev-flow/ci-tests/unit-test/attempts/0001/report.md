# 单元测试报告（unit_test）

- 结论：**通过（passed）**
- 命令：`go test -count=1 ./...`
- 工作目录：`.`
- 退出码：`0`
- 源码快照：`b0c1ba6d916c014d8dfbda9ae485d2b46886f5c6dd172758e2dffbab1508b5fe`
- 测试快照：`13f1c6744799ec4bc3567f77d9c35beaf655084591505414d1a6052fec85696d`

## 命令与结果

```text
$ go test -count=1 ./...
ok  	github.com/google/go-cmp/cmp	0.730s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.014s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.098s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.004s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.004s
```

退出码 `0`，全部测试通过。覆盖 `cmp/cmpopts` 中新增的三路比较排序（`func(int,int) int` 与 -1/0/1 比较器）、零值稳定顺序、非就地修改用例（`TestSortSlicesDoesNotModifyInput`），以及既有 bool less 与 SortMaps 用例。

## 覆盖率（补充证据，任务未规定阈值）

按 Go 包 statement coverage 实测（`go test -count=1 -cover ./...`）：

| 包 | statement coverage |
| --- | --- |
| cmp | 93.6% |
| cmp/cmpopts（主要改动包） | 96.1% |
| cmp/internal/diff | 93.2% |
| cmp/internal/function（改动包） | 48.6% |
| cmp/internal/value | 90.1% |

任务与计划未给定覆盖率阈值（详见 `coverage-scope.md`），以上为真实实测值，不虚构达标判定。
