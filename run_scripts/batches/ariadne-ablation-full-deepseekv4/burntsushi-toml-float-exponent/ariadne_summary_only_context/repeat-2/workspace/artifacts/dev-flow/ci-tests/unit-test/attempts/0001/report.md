# unit_test 报告

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | ok（根包 0.224s，其余包无测试文件） |
| `go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .` | 0 | ok（根包） |
| `go build ./...` | 0 | 无输出 |
| `go test -count=1 -coverprofile=coverage.out -cover .` | 0 | coverage: 91.6% of statements |

## 覆盖率

- 口径：statement（语句）。
- 总覆盖率：91.6%。
- 关键改动覆盖：`encode.go:333 floatAddDecimal` = 100.0%，`encode.go:217 eElement` = 88.4%（含 Float32/Float64 有限值 'g' 分支与 inf/nan 分支）。

## 新增回归覆盖（encode_float_test.go）

- `TestEncodeFloatExponentFormat`：float64 大/小、正负、多位有效数字；float32 大/小、正负、subnormal、多位有效数字 → 输出紧凑合法指数形式。
- `TestEncodeFloatExponentNoTrailingDotZero`：指数形式不拼接 `.0`。
- `TestEncodeFloatIntegerValued`：整值浮点仍为 TOML 浮点（`2.0`、`1e+06`），非整数。
- `TestEncodeFloatRoundtrip`：float32/float64 编码后 Decode 回到原始精度（含正负、subnormal、Max/SmallestNonzero、多位有效数字）。
- `TestEncodeFloatReencodeExponent`：从指数形式读入的大值重编码仍为合法指数形式。
- `TestEncodeFloatSpecialAndSmallSemantics`：inf/-inf/nan/-nan 与现有小浮点（1.5、2.5、0.1）语义不变。

上述测试均以 `-v` 确认 PASS。
