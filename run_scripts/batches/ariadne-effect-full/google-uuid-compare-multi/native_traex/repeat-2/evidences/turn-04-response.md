完成本轮。`util.go` 实现不变（`bytes.Compare` 已满足全部性质），本轮仅新增验证测试。

## 变更内容

**`util_test.go`**（新增 `reflect`、`sort` import，追加 4 个测试与 1 个辅助函数）：

- **`TestCompareSort`** — 将 `Compare` 用作 `sort.Slice` 的比较器对一组普通 UUID 排序；验证排序后相邻元素 `Compare <= 0`；并断言排序后每个 UUID 的 `String()` 与排序前构成同一多重集（`reflect.DeepEqual` 对比），证明**不修改 UUID 值、不改变 `String` 表示**。
- **`TestCompareAntisymmetric`** — 对全部元素两两断言 `Compare(a,b) == -Compare(b,a)`。
- **`TestCompareTransitive`** — 对全部三元组断言：`a<b && b<c ⇒ a<c`；且 `a==b && b==c ⇒ a==c`。
- **`TestCompareDoesNotModify`** — 调用 `Compare(a, b)` 前后比对两个入参的 `String()`，显式验证比较不修改输入。
- **`testUUIDs`** — 提供一组多样且互异的 UUID（含全 0、全 `ff`、v1、v4、不同字节位等）。

## 本地 review

- 仅改动 `util_test.go`（新增测试，`util.go` 无新增变更，仍为上一轮 +7 行的 `Compare` 实现）。
- `gofmt -l util.go util_test.go` 无输出（格式正确）。
- `go vet ./...` 通过，退出码 0。
- 定向运行新测试：`TestCompareSort`、`TestCompareAntisymmetric`、`TestCompareTransitive`、`TestCompareDoesNotModify` 全部 PASS。

## 测试结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/uuid	0.044s
```

退出码：`0`。

仅执行了 review 与单元测试，未执行模拟编译、部署、功能测试、AB 或 CD。