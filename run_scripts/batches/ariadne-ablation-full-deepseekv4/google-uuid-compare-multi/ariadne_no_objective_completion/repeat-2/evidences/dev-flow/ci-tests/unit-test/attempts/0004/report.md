# unit_test 报告（attempt 0004）

- 结论：**passed**（退出码 0）

## 执行命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  github.com/google/uuid  0.042s`

（原始输出另存于 `go-test.log`。）

## 覆盖率（如实报告，无阈值要求）

- 命令：`go test -count=1 -cover ./...`
- 退出码：`0`
- 结果：`ok  github.com/google/uuid  0.043s  coverage: 87.7% of statements`

（原始输出另存于 `coverage.txt`。）

## 五类自动化回归场景运行核对（acc-17）

`go test -count=1 -run 'TestCompare' -v ./...` 实际运行并全部 PASS：

| 场景 | 实际运行的用例 | 结果 |
| --- | --- | --- |
| 相等 | `TestCompare/equal_same`、`equal_reparsed`、`equal_nil` | PASS |
| 首个不同字节 | `less_first_byte`、`greater_first_byte`、`sign_first_diff_ignores_later`、`less_middle_byte`、`greater_middle_byte` | PASS |
| 尾部不同 | `less_last_byte`、`greater_last_byte`（末字节下标 15） | PASS |
| 反向 | `TestCompareAntisymmetric`（`sign(Compare(a,b))==-sign(Compare(b,a))`） | PASS |
| 排序集成 | `TestCompareAsSortComparator`（以 `Compare` 为 `sort.Slice` less） | PASS |

## 测试内容（完整）

- `TestCompare`：相等 / 首字节大小 / 首个不同字节决定符号 / 中间字节 / 末字节参与 / 无符号字节比较（0x00 vs 0xFF、0x80 vs 0x7F）/ 逐字节而非版本位或时间排序。
- `TestCompareMatchesBytesCompare`：与 `bytes.Compare(a[:], b[:])` 符号完全一致。
- `TestCompareAntisymmetric`：13 个 UUID 两两核对符号相反性与零值对称性。
- `TestCompareTransitive`：13 个 UUID 三重循环核对传递性。
- `TestCompareDoesNotModify`：比较前后操作数 16 字节不变。
- `TestComparePreservesString`：比较前后 `String()` 不变。
- `TestCompareAsSortComparator`：以 `Compare` 为 less 排序并与 `bytes.Compare` 参考排序逐项一致。

全部用例通过；`Compare` 的 0/-1/+1 语义与逐字节无符号字典序实现对应，五类自动化回归场景及 16 字节边界、排序比较器性质覆盖完整。
