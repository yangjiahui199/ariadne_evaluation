完成。本轮仅改动了 `util_test.go`，`util.go` 与实现保持不变（上一轮新增的 `Compare` 无需改动）。

**本轮变更内容（`util_test.go`）**

新增/扩充了边界与语义覆盖，并把断言从“仅比较符号”收紧为“精确比较 -1/0/+1”：

- `equal` / `nil equal` — 相等返回 0。
- `first differing byte decides` — `a[0] < b[0]` 时，即使 `a[1] > b[1]`，结果仍为 -1，验证首个不同字节决定结果。
- `unsigned bytes` — `0x80 > 0x7f`，验证按无符号字节比较（128 而非 -128）。
- `unsigned max byte` — `0xff > 0x00`，验证无符号最大值不被当作 -1。
- `last byte less/greater` — 仅第 15 字节不同，验证末字节参与比较。
- `not version ordering` — `a` 版本 15、`b` 版本 1，但 `a[0] < b[0]`，故 `a < b`，验证不是按版本位排序。
- `TestCompareAntisymmetric` — 验证 `Compare(a,b)` 与 `Compare(b,a)` 符号相反。

**本地 review**

- 所有用例都直接作用于 16 字节原始表示，比较的是字节本身而非文本或版本语义。
- 未改动 UUID 表示、生成或解析；未引入新依赖。

**测试结果**

命令：`go test -count=1 ./...`

```
ok  	github.com/google/uuid	0.038s
EXIT_CODE=0
```

详细子测试：

```
--- PASS: TestCompare (0.00s)
    --- PASS: TestCompare/equal
    --- PASS: TestCompare/nil_equal
    --- PASS: TestCompare/first_differing_byte_decides
    --- PASS: TestCompare/unsigned_bytes
    --- PASS: TestCompare/unsigned_max_byte
    --- PASS: TestCompare/last_byte_less
    --- PASS: TestCompare/last_byte_greater
    --- PASS: TestCompare/not_version_ordering
--- PASS: TestCompareAntisymmetric (0.00s)
```

退出码 0，全部通过。未执行模拟编译、部署、功能测试、AB 或 CD。