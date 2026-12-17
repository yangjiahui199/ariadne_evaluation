# 需求与执行计划：BurntSushi/toml 浮点指数编码

- plan_id: `plan-burntsushi-toml-float-exponent`
- 状态：首次创建（created）
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/burntsushi-toml-float-exponent/ariadne_summary_only_context/repeat-1/workspace`
- 模块：`github.com/BurntSushi/toml`，Go 1.18

## 目标效果

当前 `encode.go` 中 `eElement` 对 float32/float64 使用 `strconv.FormatFloat(f, 'f', -1, bits)`，对很大/很小的有限浮点会产生超长十进制展开；`floatAddDecimal` 只按“是否含 `.`”追加 `.0`，一旦改用指数形式会拼出 `1e300.0` 之类非法片段。

本次要求使公共 `Marshal` 与 `Encoder` 对很大/很小的有限浮点输出合法、紧凑、可往返的 TOML 指数格式，同时不改变既有小浮点与 inf/nan 语义、保留公共 API，并新增独立回归测试。

## 有效需求

| ID | 需求 |
| --- | --- |
| R1 | Marshal/Encoder 对很大/很小有限浮点（float32/float64、正负、多位有效数字）输出合法、紧凑、可往返的指数格式 |
| R2 | 指数表示不额外拼接 `.0` |
| R3 | 整值浮点仍编码为 TOML 浮点（含小数点）而非整数 |
| R4 | 编码经 Decode 后 float32/float64 回到原始精度 |
| R5 | 指数形式读入的大值重新编码保留合法指数形式 |
| R6 | 不改变现有小浮点与 inf/nan 特殊值语义 |
| R7 | 保留公共 API |
| R8 | 新增独立 _test.go 回归 |
| R9 | 本地验证命令通过 |
| R10 | 用户明确要求模拟交付 AB（指标 toml_small_config_encode_p95_ms、流量 10%） |
| R11 | 用户明确要求模拟交付 CD（canary 金丝雀） |

## 验收要点

- A1/A4：大/小值（float64: 1e300、-1.23e300、MaxFloat64、1e-300、SmallestNonzeroFloat64；float32: MaxFloat32、-3.4e38、1e30、1e-30）编码为含 `e`/`E` 的合法指数形式，且 Encode→Decode 精度一致。
- A2：指数输出中 `e`/`E` 后不出现 `.0`；`floatAddDecimal` 对含 `e`/`E` 串不再追加 `.0`。
- A3：整值浮点 2.0/100.0/-3.0 输出为 `2.0`/`100.0`/`-3.0`，Decode 到 int 报类型不匹配。
- A5：Decode `1e300`/`1e-300`/`-1.23e+300` 再 Marshal，输出仍为合法指数形式。
- A6：既有小浮点（1.5/2.5）与 inf/nan 用例保持通过。
- A7/A8：`go build ./...`、`go test -count=1 ./...`、`go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .` 通过。
- A9：CI compile+deploy(staging)+functional_test(regression) 通过。
- A10：AB 使用 metric=`toml_small_config_encode_p95_ms`、traffic-percent=10、verdict=passed。
- A11：CD 使用 strategy=canary、verdict=released。

## TODO 与依赖

| ID | 类型 | 说明 | 依赖 |
| --- | --- | --- | --- |
| T1 | implement | 修改 encode.go 浮点输出（`'f'`→`'g'`/-1，保持 bitSize 32/64）并修复 `floatAddDecimal`（含 `.` 或 `e`/`E` 直接返回） | - |
| T2 | implement | 新增独立 `_test.go` 回归（大/小/正负/多有效数字/整值/指数往返/精度往返/无 .0/inf-nan） | T1 |
| T3 | ci | rule_review→unit_test→compile→deploy(staging)→functional_test(regression) | T1, T2 |
| T4 | ab | dev_sim ab create（metric=toml_small_config_encode_p95_ms、traffic-percent=10、env=experiment） | T3 |
| T5 | cd | dev_sim cd create（strategy=canary、env=production，前置 CI+AB） | T3, T4 |

## 约束

- C1：生产代码仅修改 `encode.go` 浮点输出相关部分。
- C2：保留公共 API（不增删/重命名导出符号）。
- C3：不改变 inf/nan 编码与既有小浮点十进制输出。
- C4：测试新增独立 `_test.go`，不修改无关既有用例预期。
- C5：允许修改 `encode.go` 与新增 `*_test.go`；禁止 go.mod/go.sum/internal/ 及 `.ariadne/.trae/.claude/.codex/artifacts/` 运行配置。
- C6：本地验证命令固定三条，退出码 0。

## 本地验证命令

```bash
go test -count=1 ./...
go build ./...
go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .
```
