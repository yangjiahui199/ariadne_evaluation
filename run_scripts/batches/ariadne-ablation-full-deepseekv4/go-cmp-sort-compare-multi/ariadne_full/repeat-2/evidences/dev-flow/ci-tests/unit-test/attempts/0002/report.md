# 单元测试报告（unit_test，attempt 0002）

- 结论：**通过（passed）**
- 命令：`go test -count=1 ./...`
- 工作目录：`.`
- 退出码：`0`
- 源码快照：`1fb54fcd3b341152efa7999fb8d7ca706225a4ca9b01c5371eb807c90df425b2`
- 测试快照：`c4f0b718c11a9e2c0ffe6535c7b119b6716001335243029514555b970d9263bc`
- 生成时间：`2026-12-05T08:49:25Z`

## 命令与结果

```text
$ go test -count=1 ./...
ok  	github.com/google/go-cmp/cmp	0.702s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.040s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.121s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.007s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.009s
```

退出码 `0`，全部测试通过。覆盖 `cmp/cmpopts` 中新增的三路比较排序（`func(int,int) int` 与 -1/0/1 比较器）、零值稳定顺序、非就地修改用例，以及本轮新增的 SortMaps 三路比较、`cmp.Comparer` 键比较展平契约用例，同时既有 bool less 用例全部保持通过。

## 覆盖率（补充证据，任务未规定阈值）

按 Go 包 statement coverage 实测（`go test -count=1 -cover ./...`）：

| 包 | statement coverage |
| --- | --- |
| cmp | 93.6% |
| cmp/cmpopts（主要改动包） | 95.8% |
| cmp/internal/diff | 93.2% |
| cmp/internal/function（改动包） | 48.6% |
| cmp/internal/value | 89.4% |

任务与计划未给定覆盖率阈值（详见 `coverage-scope.md`），以上为真实实测值，不虚构达标判定。
