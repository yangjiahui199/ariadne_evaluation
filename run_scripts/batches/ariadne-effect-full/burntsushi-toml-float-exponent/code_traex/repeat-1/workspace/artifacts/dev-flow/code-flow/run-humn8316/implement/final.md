完成。

本阶段 `dev_flow/implement` 已完成并核验通过，固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。

实现内容：
- `encode.go`：float32/float64 有限值分支由 `FormatFloat(..., 'f', -1, bits)` 改为 `'g'`，使很大/很小有限浮点输出合法 TOML 指数形式；`floatAddDecimal` 仅对既无小数点也无 `e`/`E` 指数的结果追加 `.0`，保证整值浮点仍编码为浮点（如 `1.0`），指数形式不追加 `.0`（如 `1e+100`）。`inf`/`nan` 分支未改动。
- 新增独立回归 `encode_float_test.go`，覆盖大/小值、正负、float32/float64、多位有效数字、整值浮点、往返 Decode 精度、指数形式重编码、inf/nan 不变及 Marshal/Encoder 双入口。

本地验证全部通过：
- `go build ./...` ✓
- `go test -count=1 ./...` ✓
- `go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .` ✓
- `gofmt -l encode.go encode_float_test.go` 无输出 ✓

业务产物已落盘：`scope.json`/`baseline.json`、`implementation.json`、`source.json`、`gate.json`（四项门禁 passed）、`changes.diff`、`changes.jsonl`、`input.json`、`logs/implement.log`。CI/AB/CD 属后续节点，未在本阶段标记完成。