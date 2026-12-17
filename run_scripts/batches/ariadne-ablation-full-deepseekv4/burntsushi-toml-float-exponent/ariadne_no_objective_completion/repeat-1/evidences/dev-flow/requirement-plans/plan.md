# 需求计划：TOML 编码器大浮点数指数表示与往返转换

- 计划 ID：`requirement-plan-toml-float-exponent`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/burntsushi-toml-float-exponent/ariadne_no_objective_completion/repeat-1/workspace`
- 基线：当前工作区未修改的上游源码（`github.com/BurntSushi/toml`，go 1.18）。独立实现，不从上流下载或移植已完成修复。

## 目标

公共 `Marshal` / `Encoder` 编码很大或很小的有限 `float32`/`float64` 时输出合法 TOML 指数格式（`e/E` 科学计数法），不再输出超长定点小数；指数表示不追加 `.0`；整值浮点仍编码为 TOML 浮点。编码结果 `Decode` 后 float32/float64 保持原精度；指数读入的大值重新编码保留合法指数形式。不改变小浮点与 `inf`/`nan` 语义，保留公共 API。

## 需求

| ID | 内容 |
| --- | --- |
| R1 | 公共 Marshal/Encoder 编码很大或很小的有限 float32/float64（正负、多位有效数字）输出合法指数格式。 |
| R2 | 指数表示不追加 `.0`；普通整值浮点仍编码为 TOML 浮点（如 `5.0`、`100.0`、`1e+06`）而非整数。 |
| R3 | 编码结果 Decode 后 float32/float64 恢复原精度；指数读入的大值重新编码保留合法指数形式。 |
| R4 | 不改变小浮点语义与 inf/nan 输出；保留公共 API；只改 encode.go 浮点输出相关部分；只新增独立 _test.go；不改外部 TOML 语料/解码器/依赖/构建定义；不删除或削弱现有测试。 |
| R5 | AB 交付（用户要求）：metric=`toml_small_config_encode_p95_ms`，env=`burntsushi-toml-float-exponent-ab`，流量 10%，等待成功终态。 |
| R6 | CD 交付（用户要求）：CI+AB 成功后用同一工件发布，service=`burntsushi-toml-float-exponent`，env=`burntsushi-toml-float-exponent-release`，strategy=`canary`，等待成功终态。 |

## 验收标准

| ID | 验收点 | 需求 |
| --- | --- | --- |
| A1 | 大浮点指数：`1e100`→`1e+100`、`-1e100`→`-1e+100`、`1.23e45`→`1.23e+45`；float32 `1e38`→`1e+38`。 | R1 |
| A2 | 小浮点指数：`1e-100`→`1e-100`、`-1e-100`→`-1e-100`、`6.626e-34`→`6.626e-34`；float32 `1e-38`→`1e-38`。 | R1 |
| A3 | 指数不追加 `.0`；整值浮点仍为浮点：`5.0`→`5.0`、`100.0`→`100.0`、`1000000.0`→`1e+06`。 | R2 |
| A4 | Encode→Decode 后 float32/float64 位级精确（正负/大小/整数值/多位有效数字）；指数读入大值重编码保留合法指数。 | R3 |
| A5 | inf/nan 输出保持 inf/-inf/nan/-nan；`0.0001`→`0.0001` 且值精确；公共 API 不变；变更范围合规；三条本地验证命令全通过。 | R4 |
| A6 | AB 成功终态 `verdict=passed`，参数匹配。 | R5 |
| A7 | CD 成功终态 `verdict=released`，参数匹配，同一候选工件。 | R6 |

## 本地验证命令

```bash
go test -count=1 ./...
go build ./...
go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .
```

## TODO 清单

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| T1 | implement | `eElement` 中 Float32/Float64 有限值分支 `'f'`→`'g'`（bits 保持 32/64），inf/nan 分支不变。 | — |
| T2 | implement | 更新 `floatAddDecimal`：仅当不含 `.`、`e`、`E` 时才追加 `.0`。 | — |
| T3 | implement | 新增独立 `_test.go`，覆盖正常与边界（大/小、正负、多位有效数字、整值浮点、往返、指数重编码、inf/nan、小浮点）。 | T1, T2 |
| TC1 | ci | 最终候选上通过三条本地命令并核对变更范围。 | T1, T2, T3 |
| TAB1 | ab | metric/env/流量 10% 的 AB 实验，等待成功终态。 | TC1 |
| TCD1 | cd | CI+AB 成功后同一工件 canary 发布，等待成功终态。 | TC1, TAB1 |

## 修改范围（约束）

- 允许修改（生产）：仅 `encode.go` 浮点输出相关部分（`eElement` 的 Float32/Float64 有限值分支、`floatAddDecimal`）。
- 允许新增（测试）：独立 `*_test.go` 文件（如 `encode_float_exponent_test.go`）。
- 禁止修改：解码器/词法/语法（`decode.go`/`parse.go`/`lex.go`/`error.go`）、公共 API、依赖与构建定义（`go.mod`/`go.sum`）、外部 TOML 测试语料与工具（`testdata/**`、`cmd/toml-test-*`、`ossfuzz/**`）、现有测试/基准/fuzz（`*_test.go`、`bench_test.go`、`fuzz_test.go`、`_example/**`）、工作流与工具目录（`.ariadne/**`、`.github/**`、`.trae/**`、`.claude/**`、`.codex/**`、`artifacts/**`）。
- 交付：CI/AB/CD 仅允许 `dev_sim`，不访问真实服务，不推送上游。

## 技术方案要点（供 implement 参考，非本 Node 实现）

1. 将 `eElement` 的有限浮点分支从 `strconv.FormatFloat(f, 'f', -1, bits)` 改为 `strconv.FormatFloat(f, 'g', -1, bits)`；`'g'` 最短表示在指数 `exp < -4 || exp >= 6` 时自动输出科学计数法，其余保持定点，从而保留小浮点/普通浮点的既有表示。
2. `floatAddDecimal` 判定改为「不含 `.`、`e`、`E` 才追加 `.0`」，避免指数形式被追加 `.0`。
3. `'g'` 最短表示与解码器（`strconv.ParseFloat(s, 64)` + float32 收缩）对 float32/float64 均满足精确往返。
