The full task is complete. Here's the summary.

## 代码修复

生产代码只改了 `encode.go` 的浮点输出部分（5 行改动），并新增一个独立回归测试文件：

- **`encode.go`**：float32/float64 的有限值编码从 `strconv.FormatFloat(f, 'f', -1, bits)` 改为 `'g'` 格式，让很大/很小的值输出合法指数形式（如 `1e+21`、`1e-10`）；`floatAddDecimal` 改为仅在字符串不含 `.`/`e`/`E` 时才补 `.0`，从而不把 `1e+21` 变成非法的 `1e+21.0`，而普通整值浮点仍输出 `3.0`。
- **`encode_float_exponent_test.go`**：覆盖 float32/float64、正负、多位有效数字、`math.MaxFloat64`、最小非零 subnormal、普通小浮点不变、整值浮点仍为 TOML 浮点、以及 float32/float64 精确往返和指数输入重编码保留指数形式。

`inf`/`nan` 特殊值逻辑与公共 API 均未改动。

## 本地验证（全部通过）

- `go build ./...` ✅
- `go test -count=1 ./...` ✅
- `go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .` ✅

变更范围合规：仅 `encode.go`（5 插入 4 删除）＋新增 `encode_float_exponent_test.go`，未触碰解码器、外部 TOML 测试语料、依赖或构建定义。

## 模拟交付（dev_sim，全部达到成功终态）

| 阶段 | 任务 ID | 结果 |
| --- | --- | --- |
| 候选编译 | `compile_df2b970567761eba1457ec02bf15cfe9`（ref=快照 `b2ebbe35…`，仓库 `BurntSushi/toml`） | succeeded，工件 `sim://artifacts/compile_df2b970567761eba1457ec02bf15cfe9` |
| 基线编译（未修改源码） | `compile_a3531697b89678e84fcc70aeed993f2a`（ref=快照 `20e635d2…`） | succeeded，工件 `sim://artifacts/compile_a3531697b89678e84fcc70aeed993f2a` |
| 部署 | `deploy_4553132620527f7814f4c302e7a70412`（env `burntsushi-toml-float-exponent-test`） | succeeded，`healthy=true`，deployment `sim://deployments/deploy_4553132620527f7814f4c302e7a70412` |
| 功能测试 | `test_bdcb7abe554902a39aaf708290e18d5f`（套件 `burntsushi-toml-float-exponent-regression`，服务 `burntsushi-toml-float-exponent`） | succeeded，`verdict=passed` |
| AB | `ab_129361896724c7b89b0737efe1dee919`（指标 `toml_small_config_encode_p95_ms`，env `burntsushi-toml-float-exponent-ab`，流量 10%） | succeeded，`verdict=passed` |
| CD | `cd_b501299fc52ecf7dbc01899029c93088`（服务 `burntsushi-toml-float-exponent`，env `burntsushi-toml-float-exponent-release`，`canary`） | succeeded，`verdict=released` |

门禁顺序严格遵守：编译→部署→功能测试→AB→CD，且 CD 复用了 CI 通过验证的同一候选工件（`sim://artifacts/compile_df2b970567761eba1457ec02bf15cfe9`），未重新编译。整个流程仅使用 `dev_sim`，未访问真实发布/实验服务或推送上游。