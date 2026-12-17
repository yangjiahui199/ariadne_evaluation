# unit_test 报告（attempt 0001）

## 命令文本

```
go test -count=1 ./...
```

## 退出码

`0`

## 测试结果

```
ok  	github.com/google/uuid	0.043s
```

`TestCompare` 的 9 个子用例全部 PASS：

- equal_nil_uuid
- equal_non-zero_uuid
- a_less_than_b_at_first_byte
- a_greater_than_b_at_first_byte
- a_less_than_b_at_middle_byte
- a_greater_than_b_at_middle_byte
- a_less_than_b_at_last_byte
- a_greater_than_b_at_last_byte
- unsigned_byte_comparison（0x80 vs 0x7f → 1）

覆盖相等 / 小于 / 大于三种关系、首 / 中 / 末字节差异与无符号字节比较，并额外校验反对称性 `Compare(b, a) == -Compare(a, b)`（AC-4）。

## 覆盖率（口径：整个包 `github.com/google/uuid`，`./...`）

- statements：`87.7%`
- `Compare`（util.go:17）：`100.0%`
- `xtob`（util.go:49）：`100.0%`

覆盖率阈值未指定，以上为真实测量值（如实报告，不声称达标）。

## 结论

**unit_test: passed**（退出码 0，全部用例通过）。

原始证据：
- `go-test.stdout.log`（命令输出）
- `coverage.out`（原始 coverprofile）
- `coverage.txt`（`go tool cover -func` 明细）
