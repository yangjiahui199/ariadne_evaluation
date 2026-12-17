# unit_test 报告（attempt 0003）

- 结论：**passed**（退出码 0）

## 执行命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  github.com/google/uuid  0.050s`

（原始输出另存于 `go-test.log`。）

## 覆盖率（如实报告，无阈值要求）

- 命令：`go test -count=1 -cover ./...`
- 退出码：`0`
- 结果：`ok  github.com/google/uuid  0.046s  coverage: 87.7% of statements`

（原始输出另存于 `coverage.txt`。）

## 测试内容（完整）

- `TestCompare`：
  - 相等：equal_same / equal_reparsed / equal_nil；
  - 首字节大小：less_first_byte / greater_first_byte；
  - 首个不同字节决定符号、后续字节不影响：sign_first_diff_ignores_later；
  - 中间字节大小：less_middle_byte / greater_middle_byte；
  - 末字节（下标 15）参与比较：less_last_byte / greater_last_byte；
  - 无符号字节比较：unsigned_00_lt_ff（0x00 < 0xff）、unsigned_80_gt_7f（0x80 > 0x7f）；
  - 逐字节字典序而非版本位/时间排序：bytewise_not_version。
- `TestCompareMatchesBytesCompare`：9 个 UUID 两两组合核对与 `bytes.Compare(a[:], b[:])` 符号完全一致。
- `TestCompareAntisymmetric`：13 个 UUID 两两核对 `sign(Compare(a,b)) == -sign(Compare(b,a))` 与零值对称性。
- `TestCompareTransitive`：13 个 UUID 三重循环核对 `Compare(a,b)<=0 && Compare(b,c)<=0 ⇒ Compare(a,c)<=0`。
- `TestCompareDoesNotModify`：比较前后对两个操作数做快照比对，确认 16 字节不变。
- `TestComparePreservesString`：比较前后核对 `a.String()` / `b.String()` 不变。
- `TestCompareAsSortComparator`：以 `Compare` 作为 `sort.Slice` less 函数排序，并核对结果与 `bytes.Compare` 参考排序逐项一致。

全部用例通过；`Compare` 的 0/-1/+1 语义与逐字节无符号字典序实现对应，反对称、传递、不修改输入、String 表示不变及 16 字节边界用例覆盖完整。
