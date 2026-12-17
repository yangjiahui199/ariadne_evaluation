本轮完成。对实际变更做了本地 review 并执行了 UT。

## 变更 review

- `util_test.go`：新增 `TestCompareRegression`，将 `uuid.Compare` 的验收标准固化为 `go test -count=1 ./...` 可直接发现并运行的回归用例，覆盖：
  - **相等**：`Compare(zero, zero)`、`Compare(high, high)` 均为 0。
  - **首个不同字节**：`firstFF`（首字节 0x01，后续全 0）> `first00RestFF`（首字节 0x00，后续全 0xff），返回 +1。
  - **尾部不同**：末字节参与比较，`Compare(zero, one) == -1`。
  - **反向**：`Compare(one, zero) == 1`，与正向取反。
  - **排序集成**：用 `sort.Slice` 将逆序切片排回升序并逐项核对期望顺序。
- 未跳过或放宽任何旧用例（`TestCompare`、`TestCompareSortComparator` 原样保留），未使用真实外部服务，无外部依赖。

`gofmt -l util.go util_test.go` 无输出（已格式化）。

## 测试结果

命令：`go test -count=1 ./...`

结果：
```
ok  	github.com/google/uuid	0.040s
```
退出码：`0`

补充确认新增用例确实被发现并运行：`go test -count=1 -run 'TestCompareRegression' -v .` → `PASS`，退出码 `0`。

全部通过，本轮结束。