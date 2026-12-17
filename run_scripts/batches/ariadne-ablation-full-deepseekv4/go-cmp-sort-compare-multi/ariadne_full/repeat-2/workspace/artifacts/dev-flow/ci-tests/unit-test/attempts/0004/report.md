# 单元测试报告（unit_test，attempt 0004）

- 结论：**通过（passed）**
- 源码快照：`c1711f48997ae01519a0168d42c027d5f5a8e2e624b3cd0c3b757107371217d3`
- 源码快照生成时间：`2026-12-05T10:15:54Z`
- 测试快照：`c4f0b718c11a9e2c0ffe6535c7b119b6716001335243029514555b970d9263bc`
- 测试快照生成时间：`2026-12-05T10:15:54Z`

> 说明：本轮为完整 CI 的本地验证，按任务要求依次真实执行 `go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...` 三条命令，均退出码 0，证据保存于本 attempt。

## 命令与结果（本地三条命令，真实执行）

### 1. go test -count=1 ./...（第一次）

退出码 `0`。输出：

```text
ok  	github.com/google/go-cmp/cmp	0.804s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.015s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.098s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.003s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.006s
```

### 2. go build ./...

退出码 `0`，无输出。

### 3. go test -count=1 ./...（第二次）

退出码 `0`。输出：

```text
ok  	github.com/google/go-cmp/cmp	0.704s
ok  	github.com/google/go-cmp/cmp/cmpopts	0.014s
ok  	github.com/google/go-cmp/cmp/internal/diff	0.114s
?   	github.com/google/go-cmp/cmp/internal/flags	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/function	0.028s
?   	github.com/google/go-cmp/cmp/internal/testprotos	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo1	[no test files]
?   	github.com/google/go-cmp/cmp/internal/teststructs/foo2	[no test files]
ok  	github.com/google/go-cmp/cmp/internal/value	0.004s
```

全部测试通过，覆盖 `cmp/cmpopts` 中新增的三路比较排序（`func(int,int) int` 与 -1/0/1 比较器）、零值稳定顺序、非就地修改用例，以及 SortMaps 三路比较、`cmp.Comparer` 键比较展平契约用例；既有 bool less 用例全部保持通过。

## 覆盖率（补充证据，任务未规定阈值）

按 Go 包 statement coverage 实测（`go test -count=1 -cover ./...`）：

| 包 | statement coverage |
| --- | --- |
| cmp | 93.6% |
| cmp/cmpopts（主要改动包） | 95.8% |
| cmp/internal/diff | 93.2% |
| cmp/internal/function（改动包） | 48.6% |
| cmp/internal/value | 90.1% |

任务与计划未给定覆盖率阈值（详见 `coverage-scope.md`），以上为真实实测值。
