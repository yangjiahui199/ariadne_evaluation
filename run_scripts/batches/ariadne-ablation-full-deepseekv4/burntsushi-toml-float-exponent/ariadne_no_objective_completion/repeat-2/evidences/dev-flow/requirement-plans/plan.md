# 需求计划：修复 TOML 编码器的大浮点数指数表示与往返转换

- 计划 ID：`burntsushi-toml-float-exponent`
- 仓库：`BurntSushi/toml`（业务根目录 `.`，Go 包 `toml`）
- 计划动作：`created`（首次创建）
- 创建时间：2026-12-04T08:56:56Z

## 目标

公共 `Marshal` 与 `Encoder` 目前对有限浮点一律用定点小数（`strconv.FormatFloat(f,'f',-1,bits)` + 追加 `.0`），导致很大/很小浮点被拉长为超长定点文本，且读入时的指数形式无法保留。本需求让公共编码入口对很大/很小有限浮点输出合法、紧凑、可往返的指数表示，同时不改变既有小浮点与 `inf`/`nan` 语义、保留公共 API。

## 需求要点

| ID | 需求 |
| --- | --- |
| R1 | 很大/很小的有限浮点（float32/float64、正负、多位有效数字）输出合法 TOML 指数格式 |
| R2 | 指数表示不额外拼接 `.0`；普通整值浮点仍编码为 TOML 浮点而非整数 |
| R3 | 编码结果 Decode 后 float32/float64 回到对应原始精度；指数形式读入的大值重编码保留合法指数形式 |
| R4 | 不改变现有小浮点与 inf/nan 语义；保留公共 API |
| R5 | 生产代码只改 encode.go 浮点输出相关部分；允许新增独立 _test.go；不改解码器/testdata/依赖/构建定义；不删除或削弱测试；基于未修改上游源码独立实现 |
| R6 | 本地三命令通过：go test -count=1 ./...、go build ./...、go test -count=1 -run 'Encode\|Roundtrip\|RoundTrip\|Toml' . |
| R7 | CI 交付（用户要求）：dev_sim 编译 + 部署 burntsushi-toml-float-exponent-test + 功能套件 burntsushi-toml-float-exponent-regression |
| R8 | AB（用户要求）：指标 toml_small_config_encode_p95_ms、环境 burntsushi-toml-float-exponent-ab、流量 10% |
| R9 | CD（用户要求）：服务 burntsushi-toml-float-exponent、环境 burntsushi-toml-float-exponent-release、策略 canary，发布同一已验证工件 |

## 实现方向（供 implement 参考，不替代其判断）

- `encode.go` 中 `reflect.Float32` / `reflect.Float64` 分支的有限浮点格式化改用最短往返表示 `strconv.FormatFloat(f, 'g', -1, 32|64)`。
- `floatAddDecimal` 仅在字符串既不含 `.` 也不含 `e`/`E` 时追加 `.0`，从而：整值浮点仍得到 `1.0`/`100.0`，指数形式（如 `1e+21`、`1e-05`）不再被拼成非法的 `1e+21.0`。
- `inf`/`nan`/`-inf`/`-nan` 分支保持现状。
- 新增独立 `*_test.go`（如 `encode_float_exponent_test.go`）覆盖极大/极小、正负、多位有效数字、整值浮点、往返、小浮点不变、inf/nan。

## 验收标准

| ID | 验收 |
| --- | --- |
| AC1 | 大/小浮点样本编码为合法指数形式，覆盖 float32/float64、正负、多位有效数字 |
| AC2 | 指数形式无追加 `.0`；1.0→`1.0`、100.0→`100.0` |
| AC3 | 编码→Decode 往返后 float32/float64 与原始值相等；指数输入重编码仍为合法指数形式 |
| AC4 | 小浮点 1.5/2.5 等输出不变；inf/nan 语义不变；公共 API 不变 |
| AC5 | 规则 review 通过：仅 encode.go 浮点相关 + 新增 _test.go，未触碰解码器/testdata/依赖/构建，未削弱测试 |
| AC6 | 三条本地命令退出码 0；新增测试覆盖正常与边界行为 |
| AC7 | CI 五阶段全 passed，artifact/部署与当前源码快照绑定一致 |
| AC8 | AB 终态 succeeded 且 verdict=passed（参数见 R8） |
| AC9 | CD 终态 succeeded 且 verdict=released，发布同一已验证工件 |

## TODO 与依赖

```
T1 implement ──► T2 ci_test ──► T3 ab_validate ─┐
                                  (deps T2)     ├─► T4 cd_release
                                                ┘   (deps T2, T3)
```

- T1：实现 + 新增测试（本地三命令通过）。
- T2：CI 五阶段（repo `BurntSushi/toml`；deploy env `burntsushi-toml-float-exponent-test`、service `burntsushi-toml-float-exponent`；suite `burntsushi-toml-float-exponent-regression`）。
- T3：AB（metric `toml_small_config_encode_p95_ms`、env `burntsushi-toml-float-exponent-ab`、traffic 10%；baseline=未修改源码独立编译工件，candidate=CI artifact）。
- T4：CD（service `burntsushi-toml-float-exponent`、env `burntsushi-toml-float-exponent-release`、strategy `canary`，发布 CI/AB 同一已验证工件）。

## 关键约束

- 允许修改：`encode.go`（仅浮点输出相关部分）、新增独立 `*_test.go`。
- 受保护：`decode.go`/`parse.go`/`lex.go` 等其余生产文件、既有 `*_test.go`、`testdata/`、`go.mod`/`go.sum`、`cmd/`/`internal/`/`ossfuzz/` 等。
- 不删除或削弱测试；保留公共 API；不从上游移植修复。
- 交付平台仅 `dev_sim`，不访问真实服务、不推送上游。
- 覆盖率：任务未给定阈值，报告真实覆盖率，不伪造达标值。

## 基线

- git HEAD `9c38d6a`（"Benchmark baseline"），源码为未修改上游状态。
