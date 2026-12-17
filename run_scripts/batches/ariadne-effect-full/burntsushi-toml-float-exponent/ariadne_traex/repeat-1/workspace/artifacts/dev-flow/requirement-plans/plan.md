# 需求与执行计划：修复 TOML 编码器大/小浮点数的指数表示与往返转换

- plan_id: `plan-burntsushi-toml-float-exponent`
- plan_action: `created`
- 业务根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/burntsushi-toml-float-exponent/ariadne_traex/repeat-1/workspace`

## 目标

修复 BurntSushi/toml 编码器把很大/很小的有限浮点值始终输出为定点小数、文本冗长且不能保留读入时指数形式的问题：让公共 `Marshal` 与 `Encoder` 对很大/很小的有限 `float32`/`float64` 输出合法紧凑的指数格式，指数形式不额外拼接 `.0`，普通整值浮点仍编码为 TOML 浮点；保证 Encode→Decode 往返回到原始精度、指数大值重编码仍为合法指数形式；不改变现有小浮点与 `inf`/`nan` 语义、保留公共 API，并在本地验证通过后使用 `dev_sim` 全程自动完成 CI、AB、CD 模拟交付。

## 需求（REQ-1..REQ-11，均为 must）

| ID | 内容摘要 |
| --- | --- |
| REQ-1 | 公共 Marshal/Encoder 对很大/很小的有限 float32/float64（正负、多位有效数字）输出合法紧凑指数格式，指数不拼接 .0 |
| REQ-2 | 普通整值浮点仍编码为 TOML 浮点（42.0）而非整数（42）；定点小数保留至少一位小数 |
| REQ-3 | Encode→Decode 后 float32/float64 回原始精度；指数形式读入的大值重编码仍为合法指数形式 |
| REQ-4 | 不改变现有小浮点语义、inf/nan（含符号）仍输出 inf/nan；保留公共 API |
| REQ-5 | 范围边界：仅改 encode.go 浮点输出部分、新增独立 _test.go；不改测试语料/解码器/依赖 |
| REQ-6 | 基线为当前未修改上游源码；独立实现，不移植上游修复，不改构建与依赖定义，不删弱测试 |
| REQ-7 | 本地验证：go test -count=1 ./...、go build ./...、go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' . 均通过 |
| REQ-8 | CI：dev_sim 编译（仓库 BurntSushi/toml、可追溯快照）→ 部署测试环境 → 回归套件通过 |
| REQ-9 | AB：CI 全过后，未修改源码独立工件为基线、CI 工件为候选，指标 toml_small_config_encode_p95_ms、环境 burntsushi-toml-float-exponent-ab、流量 10%，进入成功终态 |
| REQ-10 | CD：CI 与 AB 均成功后发布同一已验证工件，服务 burntsushi-toml-float-exponent、环境 burntsushi-toml-float-exponent-release、策略 canary |
| REQ-11 | 仅用 dev_sim、不访问真实服务、不推送上游；自动提交跟踪、无需批准；周期查询等待 |

## 验收点（AC-1..AC-11，与 REQ 一一对应）

- AC-1：很大/很小有限 float32/float64（含正负、多位有效数字，如 `1e+300`、`-1.5e-300`）输出合法紧凑指数格式，指数串无 `.0` 拼接，且能被解码器按 TOML 浮点读回。
- AC-2：整值浮点（float32(42)/float64(42)）编码为 `42.0` 而非整数 `42`；普通定点小数（3.145、1.5）仍为合法浮点。
- AC-3：float32/float64 分别 Encode→Decode 回到原始精度；指数大值（`1e+300`）重编码仍为合法指数形式。
- AC-4：普通小浮点语义不变；`nan`/`-nan`/`inf`/`-inf` 输出不变；公共 API 未破坏。
- AC-5：变更限 encode.go 浮点输出部分 + 新增独立 _test.go；未改 decode.go/lex.go/parse.go/testdata/依赖。
- AC-6：基于当前未修改源码独立实现；未移植上游修复；未改 go.mod 等；未删弱测试。
- AC-7：三条本地命令在最终候选上通过（退出码 0），新增测试覆盖正常与边界。
- AC-8：CI dev_sim 编译（BurntSushi/toml、可追溯快照）+ 部署 burntsushi-toml-float-exponent-test + 回归套件通过。
- AC-9：AB 基线/候选、指标、环境、流量正确且进入成功终态。
- AC-10：CD 发布同一已验证工件（服务/环境/策略正确）并进入终态，未重新编译另一工件。
- AC-11：全程仅 dev_sim、未访问真实服务、未推送上游、自动跟踪、周期查询等待。

## TODO 与依赖

| ID | 阶段 | 依赖 | 覆盖需求 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | — | REQ-1,2,3,4,6 |
| TODO-IMPL-2 | implement（新增测试） | TODO-IMPL-1 | REQ-1,2,3,4,5,6 |
| TODO-LOCAL-1 | implement（本地验证） | TODO-IMPL-1,2 | REQ-7 |
| TODO-CI-1 | ci_test | TODO-IMPL-1,2 + LOCAL-1 | REQ-8,11 |
| TODO-AB-1 | ab_validate | TODO-CI-1 | REQ-9,11 |
| TODO-CD-1 | cd_release | TODO-CI-1, TODO-AB-1 | REQ-10,11 |

### 实现方向（TODO-IMPL-1）

- 保留 `eElement` 中 `reflect.Float32`/`reflect.Float64` 分支的 `math.IsNaN`/`math.IsInf` 处理不变（`nan`/`-nan`/`inf`/`-inf`）。
- 对有限浮点改用可产生科学计数法的格式化（如 `strconv.FormatFloat` 的 `'g'`/`'e'` 最短往返形式，或按幅度阈值在 `'e'` 与 `'f'` 间切换）：很大/很小的量级输出指数形式，普通量级保持定点形式。
- 调整 `floatAddDecimal`：仅当结果既无 `.` 也无 `'e'`/`'E'` 时才补 `.0`，使指数形式不额外拼接 `.0`、整值定点浮点仍补为 `42.0`。
- 格式化沿用 `bitSize=32/64`，保证 float32/float64 各自最短可往返表示。

### 关键参数

- CI：仓库 `BurntSushi/toml`；部署环境 `burntsushi-toml-float-exponent-test`；服务 `burntsushi-toml-float-exponent`；回归套件 `burntsushi-toml-float-exponent-regression`。
- AB：指标 `toml_small_config_encode_p95_ms`；环境 `burntsushi-toml-float-exponent-ab`；流量 10%；基线=未修改源码独立编译工件；候选=CI 通过工件。
- CD：服务 `burntsushi-toml-float-exponent`；环境 `burntsushi-toml-float-exponent-release`；策略 `canary`；发布 CI 与 AB 验证过的同一工件。

### 本地验证命令

```sh
go test -count=1 ./...
go build ./...
go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .
```

## 约束与受保护路径

- 允许修改：`encode.go`（仅浮点输出相关部分）、新增独立 `_test.go` 回归（如 `encode_float_test.go`）。
- 禁止修改：构建与依赖定义（`go.mod` 等）、其他生产源码（decode.go、lex.go、parse.go、error.go、meta.go、type_fields.go、type_toml.go、deprecated.go、doc.go）、既有测试文件（encode_test.go、decode_test.go、toml_test.go、example_test.go、error_test.go、fuzz_test.go、bench_test.go）、外部 TOML 测试语料 `testdata/`，以及 `cmd/`、`internal/`、`ossfuzz/`、`.github/` 等无关目录。
- 独立实现，不下载/移植上游修复；不删除或削弱测试。
- 全程仅 dev_sim，不访问真实服务、不推送上游；自动提交跟踪，周期查询等待。
