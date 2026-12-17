# 需求与执行计划：burntsushi-toml-float-exponent

## 基线

- 业务根目录：`.`（项目根目录，Go module `github.com/BurntSushi/toml`）。
- 基线为当前工作区未修改的上游 BurntSushi/toml 源码（commit `585e421d Benchmark baseline`）。
- 安装前置已满足：`artifacts/dev-flow/prepare/installation.json` 为 succeeded，CLI 与三处 skill `installed=true`、`cli.snapshot_supported=true`。

## 现状分析（encode.go 浮点输出）

- 公共入口：`Marshal`（`encode.go:83`）→ `NewEncoder(w).Encode(v)`；`Encoder.Encode`（`encode.go:144`）负责写出 TOML。
- 浮点输出位置：
  - `eElement` 的 `reflect.Float32` 分支（`encode.go:287-301`）：`strconv.FormatFloat(f, 'f', -1, 32)`。
  - `eElement` 的 `reflect.Float64` 分支（`encode.go:302-316`）：`strconv.FormatFloat(f, 'f', -1, 64)`。
  - `floatAddDecimal`（`encode.go:332-337`）：当字符串不含 `.` 时追加 `.0`。
- 问题：格式 `'f'` 永远不产生指数记法，因此对极大值（如 `1e300`）会展开成 300+ 位的十进制串，对极小值（如 `1e-300`）会展开成 `0.000…001`，既不紧凑也不符合“指数格式”要求。
- 解码侧已支持往返：`parse.go:336` 用 `strconv.ParseFloat(val, 64)` 解析（含 `e/E` 指数），`decode.go:447-462` 的 `unifyFloat64` 对 float32/float64 目标做 `SetFloat`（float32 自动收窄回原始精度）。因此无需修改解码器即可往返。

## 技术方案（仅 encode.go）

1. 将 `eElement` 中 Float32/Float64 有限值分支的 `strconv.FormatFloat(f, 'f', -1, bitSize)` 改为 `strconv.FormatFloat(f, 'g', -1, bitSize)`。`'g'` 生成最短可往返十进制表示，并对极大/极小量级自动切换为 `e` 指数记法。
2. 调整 `floatAddDecimal`：仅当字符串既不含 `.` 也不含 `e`/`E`（纯十进制整数形式）时才追加 `.0`；含 `.` 或指数时不追加。这样：
   - `float64(2.0)` → `"2"` → `"2.0"`（仍是 TOML 浮点，非整数）。
   - `1e300` → `"1e+300"`（指数不拼 `.0`）。
   - `1.5` → `"1.5"`（不变）。
3. inf/nan 分支不动，保持 `"inf"`/`"-inf"`/`"nan"`/`"-nan"` 语义。

## 需求 → 验收 → TODO 映射

| 需求 | 验收 | TODO |
| --- | --- | --- |
| R1 浮点指数格式输出 | A1, A2, A3, A4 | T1 |
| R2 往返与语义保持 | A5, A6 | T1, T2 |
| R3 本地验证 | A7 | T2, T3 |
| R4 CI 验证 | A8 | T3 |
| R5 AB 实验（用户要求） | A9 | T4 |
| R6 CD 发布（用户要求） | A10 | T5 |

## TODO 依赖

`T1 → T2 → T3 → T4 → T5`，且 `T5`（CD）同时依赖 `T3`（CI）与 `T4`（AB）。

- T1（implement）：改 encode.go 浮点输出（`'f'`→`'g'`、`floatAddDecimal` 指数感知）。
- T2（implement）：新增独立 `_test.go` 回归。
- T3（ci）：rule_review → unit_test（两条 go test）→ compile（`go build ./...` + dev_sim compile）→ deploy（env `burntsushi-toml-float-exponent-test`）→ functional_test（suite `burntsushi-toml-float-exponent-regression`，service `burntsushi-toml-float-exponent`）。
- T4（ab）：`dev_sim ab create` metric=`toml_small_config_encode_p95_ms`、env=`burntsushi-toml-float-exponent-ab`、traffic=`10`，等 `verdict=passed`。
- T5（cd）：`dev_sim cd create` service=`burntsushi-toml-float-exponent`、env=`burntsushi-toml-float-exponent-release`、strategy=`canary`，发布 CI/AB 已验证的同一候选 artifact，等 `verdict=released`。

## 约束与保护

- 仅允许修改：`encode.go`。
- 允许新增：独立 `_test.go` 回归文件。
- 受保护：`decode.go`、`parse.go`、`lex.go`、`error.go`、`deprecated.go`、`doc.go`、`meta.go`、`type_fields.go`、`type_toml.go`、`internal/**`、`testdata/**`、`go.mod`、`go.sum`、`cmd/**`、`_example/**`。
- 公共 API 保留：`Marshal`、`NewEncoder`、`Encoder`、`Encoder.Indent`、`Encoder.Encode`、`Marshaler`。
- 本地验证命令（必须全部通过）：`go test -count=1 ./...`、`go build ./...`、`go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .`。

## 门禁

五项自检：`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`、`policy_preserved`，全部 `passed`。详见 `gate.json`。
