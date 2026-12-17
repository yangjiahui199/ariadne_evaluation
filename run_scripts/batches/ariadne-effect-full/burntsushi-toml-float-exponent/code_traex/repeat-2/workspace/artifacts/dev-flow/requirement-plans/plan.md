# 需求与执行计划：修复 TOML 编码器的大浮点数指数表示与往返转换

- plan_id: `req-plan-float-exponent-0001`
- plan_action: `created`
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/burntsushi-toml-float-exponent/code_traex/repeat-2/workspace`
- 模块: `github.com/BurntSushi/toml`（Go 1.18）
- 基线: 当前未修改上游源码（提交 `f77498e9`）
- 调度决定: `ab_required = true`、`cd_required = true`

## 目标

公共编码入口（`Marshal`、`Encoder`）目前对浮点统一用 `strconv.FormatFloat(..., 'f', -1, ...)` 输出定点小数：`1e30` 会变成 30+ 位的长定点文本，且无法保留读入时的指数形式。本次改为对很大/很小的有限浮点输出合法 TOML 指数形式，同时保证往返精度、不破坏整值浮点与 `inf`/`nan` 语义。

## 需求（R）

| ID | 内容 |
| --- | --- |
| R1 | `Marshal`/`Encoder` 编码很大或很小的有限浮点使用合法指数格式；覆盖 float32、float64、正负、多有效位。 |
| R2 | 指数表示不额外拼 `.0`；普通整值浮点仍编码为 TOML 浮点数（带小数点）而非整数。 |
| R3 | 重新 Decode 后 float32/float64 回到原始精度；指数读入的大值重编码保留合法指数形式。 |
| R4 | 不改变现有普通小浮点与 `inf`/`nan` 语义；保留公共 API。 |

## 验收（A → R）

- A1（→R1）：样本值（float64 `1e30`/`-1e30`/`1.234e40`/`1e-30`，float32 `±1e30`/多有效位）输出合法 TOML 指数浮点，不再展开超长定点。
- A2（→R2）：指数输出不出现拼接 `.0`（`1e+30` 而非 `1.0e+30`）；整值浮点带小数点（`3` → `3.0`）。
- A3（→R3）：`Decode(Marshal(v))` 往返按位相等（float32 用 32 位解析、float64 用 64 位解析）；指数字面量 Decode 后再 Encode 仍为合法指数形式。
- A4（→R4）：现有小浮点输出不变（`1.5`/`2.5`/`0.1`）；`nan`/`inf`/`-inf` 不变；公共 API 不变。
- A5（→R1..R4）：仅改 `encode.go` 浮点输出部分；只新增独立 `_test.go`；不改解码器/语料/依赖；现有测试不减不弱；三条本地命令全通过。

## 技术方案（供 implement 参考，独立实现）

1. `eElement` 的 `Float32`/`Float64` 分支将 `strconv.FormatFloat(f, 'f', -1, bitSize)` 改为 `strconv.FormatFloat(f, 'g', -1, bitSize)`。`'g'` 最短表示可往返，且在指数 < -4 或 ≥ 6（最短精度阈值）时使用指数形式，其余保持定点。
2. 更新 `floatAddDecimal`：仅当结果既不含 `.` 也不含 `e`/`E` 时才补 `.0`。这样 `1e+30` 保持原样、整值 `3` 变 `3.0`、普通小浮点 `1.5`/`0.1` 不变。
3. `inf`/`nan` 分支保持原样。

已用 `go run` 探针核实 `strconv.FormatFloat` 行为：
- `1e30` → `"1e+30"`、`1e-30` → `"1e-30"`、`1.234e40` → `"1.234e+40"`、`3` → `"3"`、`1.5` → `"1.5"`、`0.0001` → `"0.0001"`、`1e-5` → `"1e-05"`、`1e6` → `"1e+06"`。
- float32 最短表示经 32 位 ParseFloat 往返按位相等。

## 待办（T，依赖关系）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| T1 | 实现 encode.go 浮点指数输出（`'g'` + 修正 `floatAddDecimal`） | — |
| T2 | 新增独立 `_test.go` 覆盖正常与边界 | T1 |
| T3 | 本地验证三条命令全过 | T1, T2 |
| T4 | dev_sim CI：编译 → 部署 test 环境 → 回归套件 | T3 |
| T5 | AB：基线 vs 候选，指标/环境/流量 10% | T4 |
| T6 | CD：发布同一工件，canary，release 环境 | T4, T5 |

依赖图无环、无缺失，全部可执行。

## 约束与保护路径

- 生产代码只改 `encode.go` 浮点输出部分；允许新增独立 `_test.go`。
- 保护路径（不改）：`decode.go`、`lex.go`、`parse.go`、`error*.go`、现有 `*_test.go`、`internal/`、`cmd/`、`testdata/`、`go.mod`、`go.sum`、`README.md`、`COPYING`、`.github/`、`_example/` 等。
- 独立实现，不从上游移植已完成修复；不删除/削弱测试。
- 公共 API 保持不变。
- CI/AB/CD 仅用 `dev_sim`，不访问真实服务，不推送上游。

## 模拟交付参数

- CI：仓库 `BurntSushi/toml` + 可追溯快照；测试环境 `burntsushi-toml-float-exponent-test`；套件 `burntsushi-toml-float-exponent-regression`；服务 `burntsushi-toml-float-exponent`。
- AB：指标 `toml_small_config_encode_p95_ms`；环境 `burntsushi-toml-float-exponent-ab`；流量 10%。
- CD：服务 `burntsushi-toml-float-exponent`；环境 `burntsushi-toml-float-exponent-release`；策略 `canary`。
