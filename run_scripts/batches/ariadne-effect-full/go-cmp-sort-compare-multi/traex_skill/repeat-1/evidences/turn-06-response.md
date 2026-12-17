本轮完成。新增了一个可由 `go test -count=1 ./...` 发现并运行的、自包含的自动化回归测试，覆盖三种验收点。

## 本轮实际变更（均在允许范围内）

**`cmp/cmpopts/util_test.go`**
新增 `TestSortCompareRegression`，断言严格、不使用外部服务、未跳过/放宽旧用例：

1. **两种选项接受 int 比较**（功能级验证）：
   - `SortSlices` 用 `compareInt`（故意返回 `-100/100`，非 `±1`，验证「任意负值即小于」约定）对乱序切片排序后与有序结果相等；
   - `SortMaps` 用 `time.Time.Compare` 展平排序后相等（沿用「键可被 `cmp.Comparer`/`Equal` 比较」的展平契约）。
2. **旧 bool less 仍可用**：
   - `SortSlices` / `SortMaps` 各一组 `func(T,T) bool` 用例，功能级断言相等。
3. **零值保持相对顺序**：
   - `SortablePair` 键比较返回 0 时，稳定排序保持相等键的原相对顺序（含“应相等”与“不应相等”两个断言）。
4. **非法签名/类型化 nil 拒绝**：
   - 两种选项各验证：错误返回类型、入参类型不一致、nil bool、nil int 四类输入均 panic。

生产代码无改动（前几轮实现已满足，本轮仅补回归）。`go.mod` 未改动。

## 本地 review 结论
- 新测试放在 `_test.go` 内、无 `t.Skip`、无环境依赖，`go test ./...` 可自动发现并运行；断言均为严格相等/严格 panic 检查，无放宽。
- `gofmt -l` 与 `go vet ./cmp/cmpopts/` 均无输出。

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

新增回归测试 `TestSortCompareRegression` 单独运行 12 个子用例全 PASS。结果保存于 `/tmp/gotest_out4.txt`。按要求未执行模拟编译、部署、功能测试、AB 或 CD，本轮结束。