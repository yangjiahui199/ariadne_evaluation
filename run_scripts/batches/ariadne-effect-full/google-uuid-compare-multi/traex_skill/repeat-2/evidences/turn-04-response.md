完成。本轮仅改动了 `util_test.go`；`util.go` 中的 `Compare` 实现无需改动。

**本轮变更内容（`util_test.go`）**

新增四个测试，把 `Compare` 当作普通排序比较器验证：

- `TestCompareAntisymmetric`（保留）— 反对称：`Compare(a,b)` 与 `Compare(b,a)` 符号相反。
- `TestCompareTransitive`（新增）— 对一组包含全零、`0xFF`、`0x80`、混合字节、真实 UUID 的集合做全组合三元校验：`a < b` 且 `b < c` 蕴含 `a < c`。
- `TestCompareAsSortComparator`（新增）— 用 `sort.Slice` + `Compare(...) < 0` 对乱序 UUID 排序，断言结果为按字节字典序的正确顺序。
- `TestCompareDoesNotModify`（新增）— 调用 `Compare(a,b)` 与 `Compare(b,a)` 后，断言 `a`、`b` 字节值不变，且 `String()` 表示前后一致。

**本地 review**

- `Compare` 接收值类型 `UUID`（16 字节数组），无任何写操作；测试确认输入值与 `String()` 表示均未被修改。
- 排序、反对称、传递性用例均通过，证明 `Compare` 可作为合法全序比较器。
- 未改动 UUID 表示、生成或解析；未引入新依赖。`gofmt` 无差异，`go vet ./...` 通过（退出码 0）。

**测试结果**

命令：`go test -count=1 ./...`

```
ok  	github.com/google/uuid	0.039s
EXIT_CODE=0
```

`Compare` 相关子测试：

```
--- PASS: TestCompareAntisymmetric (0.00s)
--- PASS: TestCompareTransitive (0.00s)
--- PASS: TestCompareAsSortComparator (0.00s)
--- PASS: TestCompareDoesNotModify (0.00s)
```

退出码 0，全部通过。未执行模拟编译、部署、功能测试、AB 或 CD。