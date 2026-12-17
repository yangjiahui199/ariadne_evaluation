完成本轮。`util.go` 实现不变，本轮新增自动化回归测试，均被 `go test -count=1 ./...` 直接发现并运行。

## 变更内容

**`util_test.go`**（追加 2 个回归测试）：

- **`TestCompareRegression`** — 用表驱动子测试锁定 `Compare` 契约，覆盖：
  - **相等**：`nil==nil`、`max==max`（0）；
  - **首个不同字节**：Nil vs `01…`（-1）；
  - **尾部不同 / 末字节为最末位置**：Nil vs `…-…01`（-1）、`…10` vs `…0f`（+1）；
  - **反向**：每个用例额外断言 `Compare(b,a) == -want`；
  - 边界直接以原始字节表示：Nil = 16×`0x00`，上界 = 16×`0xff`，不依赖其他 API 常量。
- **`TestCompareRegressionSort`** — 将 `Compare` 直接用作 `sort.Slice` 比较器，断言排序后全程相邻元素不出现 `> 0`。

未跳过任何旧用例、未放松任何断言，现有 `TestCompare`、`TestCompareLexicographic`、`TestCompareSort`、`TestCompareAntisymmetric`、`TestCompareTransitive`、`TestCompareDoesNotModify` 全部保留。

## 本地 review

- 仅改动 `util_test.go`（`util.go` 无新增变更）。
- `gofmt -l util.go util_test.go` 无输出（格式正确）。
- `go vet ./...` 通过，退出码 0。
- 定向运行 `TestCompareRegression` 与 `TestCompareRegressionSort` 全部 PASS（含 6 个子测试）。

## 测试结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/uuid	0.043s
```

退出码：`0`。

仅执行了 review 与单元测试，未执行模拟编译、部署、功能测试、AB 或 CD。