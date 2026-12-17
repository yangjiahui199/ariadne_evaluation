# 需求与执行计划：修复 TOML 编码器大浮点数指数表示与往返转换

- plan_id: `reqplan-burntsushi-toml-float-exponent`
- 业务根目录（相对 project_root）：`.`（`go.mod` 模块 `github.com/BurntSushi/toml`，go 1.18）
- 创建/更新时间：2026-12-04T08:51:37Z

## 目标摘要

公共 `Marshal` 与 `Encoder` 在编码很大或很小的有限浮点数（float32、float64，正负与多位有效数字）时输出合法、紧凑、可往返的 TOML 指数格式；指数表示不额外拼接 `.0`；普通整值浮点数仍编码为 TOML 浮点而非整数；编码结果重新 Decode 后 float32/float64 各自回到对应原始精度，指数形式读入的大值重编码仍保留合法指数形式；不改变现有普通小浮点及 inf/nan 特殊值语义并保留公共 API。全程模拟交付（CI/AB/CD）仅使用 `dev_sim`。

## 需求（requirements）

| ID | 标题 | 要点 |
| --- | --- | --- |
| R1 | 大/小有限浮点输出合法紧凑指数格式 | 公共 Marshal/Encoder 对很大或很小的有限浮点输出合法、紧凑、可往返的指数格式，覆盖 float32/float64、正负、多位有效数字 |
| R2 | 指数不拼 .0，整值浮点仍为浮点 | 指数形式不额外拼接 `.0`；整值浮点（3.0、-5.0）仍编码为 TOML 浮点，不编码为整数 |
| R3 | 可往返到原始精度，指数读入值保留指数 | Decode 后 float32/float64 各自回到对应精度；指数形式读入的大值重编码仍为合法指数形式 |
| R4 | 保持普通小浮点与 inf/nan 语义，保留公共 API | 不改变现有普通小浮点与 inf/nan 特殊值语义；保留公共 API |

## 验收点（acceptance）

| ID | 对应需求 | 判据 |
| --- | --- | --- |
| A1 | R1 | 很大有限浮点（1e30、-1.5e30、3.141592653589793e20 等）输出合法指数 TOML 浮点，且比定点更紧凑 |
| A2 | R1 | 很小有限浮点（1e-9、1e-30、5e-324 等）输出合法指数形式 |
| A3 | R2 | 指数输出不含 `.0`；整值浮点输出 `3.0`/`-5.0`（含小数点），不输出整数 |
| A4 | R3 | Marshal→Decode 往返逐位一致（float32 用 32 位、float64 用 64 位比较，限有限值） |
| A5 | R3 | 指数读入的大值（1e30）重编码仍为合法指数形式 |
| A6 | R4 | 普通小浮点（0.1、0.5、1.5、0.0001）仍定点且可往返；inf/-inf/nan 语义不变 |
| A7 | R4 | 公共 API 不变；现有 encode/decode/toml 测试全部通过 |

## TODO

| ID | 阶段 | 内容 | 依赖 | 完成条件 |
| --- | --- | --- | --- | --- |
| T1 | implement | 修改 encode.go 浮点输出（eElement Float32/Float64 分支 + floatAddDecimal）为按大小选择定点/指数的最短往返表示，仅对无小数点且无指数的整值追加 `.0`，保持 inf/nan 分支不变 | — | 仅 encode.go 浮点输出部分变更；A1/A2/A3 覆盖值输出合法紧凑指数且整值浮点带小数点 |
| T2 | implement | 新增独立 `_test.go` 回归，覆盖大/小有限浮点、正负、多位有效数字、指数不含 `.0`、整值浮点、往返逐位一致、指数读入重编码、普通小浮点与 inf/nan | T1 | 新测试存在且 `go test -count=1 ./...` 通过 |
| T3 | ci_test | 五阶段 CI：rule_review（变更范围）→ unit_test（本地 `go test -count=1 ./...`）+ 本地构建 `go build ./...` + 功能回归 `go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .` → compile（BurntSushi/toml，ref=source_snapshot）→ deploy（`burntsushi-toml-float-exponent-test`，服务 `burntsushi-toml-float-exponent`）→ functional_test（套件 `burntsushi-toml-float-exponent-regression`） | T1,T2 | 五阶段全部 passed，工件/部署/环境/套件与源码快照对齐 |
| T4 | ab_validate | CI 全过后，以未修改源码独立编译工件为基线、CI 同一候选为 candidate，提交 AB：metric `toml_small_config_encode_p95_ms`、env `burntsushi-toml-float-exponent-ab`、流量 10% | T3 | `dev_sim ab` get succeeded 且 verdict=passed，参数一致 |
| T5 | cd_release | CI 与 AB 都成功后发布同一验证工件（不重新编译）：service `burntsushi-toml-float-exponent`、env `burntsushi-toml-float-exponent-release`、策略 `canary` | T3,T4 | `dev_sim cd` get succeeded 且 verdict=released，参数一致 |

## 约束（constraints）

- 生产代码仅修改 `encode.go` 的浮点输出相关部分。
- 允许新增独立 `_test.go` 回归文件。
- 禁止修改解码器/解析器（decode.go、lex.go、parse.go 等）、外部 TOML 测试语料 testdata/、既有测试文件、go.mod/go.sum 构建与依赖定义、internal/、cmd/ 等。
- 禁止删除或削弱任何既有测试；禁止从上游下载或移植已完成修复；禁止访问真实发布/实验服务、禁止推送上游。
- 以当前未修改上游源码为基线独立实现。
- 未指定数值覆盖率阈值：如实报告实际覆盖率；新增测试覆盖主要正常与边界行为。
- 全程仅使用 `dev_sim`；`local_build_required=true`、本地功能命令要求执行。

## 本地验证命令

1. `go test -count=1 ./...`
2. `go build ./...`
3. `go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .`

## 模拟交付（dev_sim）

- CI：变更范围检查 + 上述本地命令；dev_sim compile（repo `BurntSushi/toml`，ref=source_snapshot）→ deploy（env `burntsushi-toml-float-exponent-test`，服务 `burntsushi-toml-float-exponent`）→ functional_test（套件 `burntsushi-toml-float-exponent-regression`）。
- AB：CI 全过后同一候选；metric `toml_small_config_encode_p95_ms`、env `burntsushi-toml-float-exponent-ab`、流量 10%。
- CD：CI 与 AB 都成功后同一验证工件；service `burntsushi-toml-float-exponent`、env `burntsushi-toml-float-exponent-release`、策略 `canary`。
