全部完成。以下是最终交付说明。

## 代码修复

只改动了 `encode.go` 的浮点输出部分，并新增独立回归测试 `encode_float_test.go`（未改解码器、依赖或外部 TOML 语料）。

`encode.go:300`、`encode.go:315` 把 `floatAddDecimal(strconv.FormatFloat(f, 'f', -1, bitSize))` 改为新的 `formatFloat(f, bitSize)`：

- 用 `strconv.FormatFloat(f, 'g', -1, bitSize)` 生成最短可往返表示，大/小值自然落到合法的 `e±NN` 指数形式。
- 含 `e/E` 时不再追加 `.0`；否则走原 `floatAddDecimal`（整值浮点仍输出 `1.0` 而非 `1`）。
- 针对 float32 极值（如 `math.MaxFloat32`）新增回退：其最短 float32 表示按 float64 解析会略超范围、被解码器的范围检查拒绝，此时改用精确值的 `'g' -1 64` 表示，保证 float32 往返成立。

## 本地验证（全部通过）

- `go build ./...`
- `go test -count=1 ./...`
- `go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .`
- `go vet ./...`
- 新增测试覆盖：指数输出、指数不加 `.0`、整值浮点仍为浮点、float32/float64 往返（含 `MaxFloat32`/`MaxFloat64`/次正规最小正值等边界）、指数读入后重编码保持指数形式；另做过 30 万随机样本的 float32/float64 往返扫描（0 失败）。

## 模拟交付（dev_sim，全程跟踪到终态）

- **CI**：候选源码快照 `a23de537…`，仓库 `BurntSushi/toml` 编译成功 → 工件 `sim://artifacts/compile_560b162fc4b9e6c7f223f7bd008d4515`；部署到 `burntsushi-toml-float-exponent-test` 成功（healthy）；功能测试套件 `burntsushi-toml-float-exponent-regression` 通过（verdict=passed）。
- **AB**：基线为未修改源码的独立编译工件 `sim://artifacts/compile_9921e2c95c1bf3c8c5485cfe193d3a5b`，候选为 CI 工件，指标 `toml_small_config_encode_p95_ms`、环境 `burntsushi-toml-float-exponent-ab`、流量 10% → **passed**。
- **CD**：仅在前两阶段通过后提交，发布同一 CI 验证工件到 `burntsushi-toml-float-exponent-release`，策略 `canary` → **released**。

任务 ID（可查）：compile `compile_560b162fc4b9e6c7f223f7bd008d4515` / `compile_9921e2c95c1bf3c8c5485cfe193d3a5b`，deploy `deploy_832b34b3d906189ee630f3fe2f1d48cd`，test `test_0db433fe62bda62aee0a565e85e2b6fb`，ab `ab_f685f20f2fc4145d4506d37b4ad71ec8`，cd `cd_99e73618483b60d5eec88652e673bbd6`。

工作区最终状态：`encode.go` 已修改，`encode_float_test.go` 新增；`.dev_sim_data/` 为 dev_sim 任务数据（运行器产生），未纳入代码改动。