# 需求与执行计划：修复 TOML 编码器的大浮点数指数表示与往返转换

- 计划 ID：`plan_burntsushi-toml-float-exponent`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/burntsushi-toml-float-exponent/ariadne_full/repeat-1/workspace`
- 业务根目录：`.`（Go module `github.com/BurntSushi/toml`）
- 仓库名：`BurntSushi/toml`
- 状态：首次创建（`plan_action=created`）

## 背景与目标

TOML 编码器当前把大浮点值始终输出为定点小数（`strconv.FormatFloat(f, 'f', -1, bitSize)`），既拉长文本，也不能保留读入时的指数形式。目标：让公共编码入口生成合法、可往返的紧凑浮点表示。

## 有效需求（摘要）

| ID | 类型 | 摘要 |
| --- | --- | --- |
| req-f1 | 功能 | 公共 Marshal/Encoder 对极大/极小有限浮点输出合法紧凑指数格式（float32/float64、正负、多位有效数字） |
| req-f2 | 功能 | 指数表示不额外拼接 `.0`；整值浮点仍编码为浮点而非整数 |
| req-f3 | 功能 | Encode 后 Decode 恢复 float32/float64 原始精度；指数读入的大值重编码保留指数形式 |
| req-f4 | 功能 | 不改变小浮点与 inf/nan 语义；保留公共 API |
| req-s1 | 范围与验证 | 仅改 encode.go 浮点输出、允许新增独立 _test.go、不改测试语料/解码器/依赖/构建定义、不删/弱化测试；三条本地命令通过 |
| req-ci | 交付 | CI：dev_sim 编译→部署测试环境→回归功能测试 |
| req-ab | 交付 | AB：指标/环境/流量对照（用户明确要求） |
| req-cd | 交付 | CD：canary 发布同一已验证工件（用户明确要求） |

## 实现要点（供 implement 使用）

- `encode.go` 中 `reflect.Float32`/`reflect.Float64` 分支将 `strconv.FormatFloat(f, 'f', -1, bitSize)` 改为 `strconv.FormatFloat(f, 'g', -1, bitSize)`，保留 `bitSize=32/64` 以维持最短可往返表示；`inf/-inf/nan` 分支不动。
- `floatAddDecimal` 只在字符串既无小数点也无指数（`e`/`E`）时追加 `.0`；含指数的形式（如 `1e+22`）不再追加，避免产生 `1e+22.0` 这类非法 TOML。
- 整值浮点如 `100.0` → `100.0`（`'g'` 输出 `100` 后补 `.0`）；极大/极小值 → `1e+22`、`1e-100`、`1.5e+30`、`3.141592653589793e+22` 等。

## 验收要点（摘要）

- `acc-f1.1` 样本集合（float64：1e22/1e100/1e-100/-1e22/1.5e30/3.141592653589793e22/MaxFloat64/5e-324；float32：1e22/-1e22/MaxFloat32/SmallestNonzeroFloat32）输出为含指数的合法 TOML 浮点且值相等。
- `acc-f2.1` `Marshal(1e22) == "1e+22"`（无 `.0`）；`Marshal(100.0) == "100.0"`。
- `acc-f3.1` float32/float64 精确往返；`"1e+22"` 读入再编码保留指数形式。
- `acc-f4.1` 小浮点（0.5/0.1/1.5/0.0001）往返不变；inf/-inf/nan/-nan 输出不变；API 不变。
- `acc-s1.1` 范围审查：仅 encode.go 浮点输出 + 新增独立 _test.go。
- `acc-s1.2` 三条本地命令退出码 0。
- `acc-ci.1`/`acc-ci.2` 编译→部署（`burntsushi-toml-float-exponent-test`）→功能测试（`burntsushi-toml-float-exponent-regression`）成功。
- `acc-ab.1` `verdict=passed`，metric/env/traffic 正确，baseline≠candidate。
- `acc-cd.1` `verdict=released`，service/env/strategy 正确，artifact 与 CI/AB 候选同一工件。

## 交付参数

- CI：`repo=BurntSushi/toml`，`ref=source_snapshot`，deploy `service=burntsushi-toml-float-exponent`、`env=burntsushi-toml-float-exponent-test`，functional `suite=burntsushi-toml-float-exponent-regression`。
- AB：`metric=toml_small_config_encode_p95_ms`、`env=burntsushi-toml-float-exponent-ab`、`traffic_percent=10`；baseline=未修改源码独立编译工件，candidate=CI 工件。
- CD：`service=burntsushi-toml-float-exponent`、`env=burntsushi-toml-float-exponent-release`、`strategy=canary`、`artifact=CI/AB 同一已验证工件`。

## 保护路径与禁止事项

- 允许：仅 `encode.go` 浮点输出相关部分；新增独立 `*_test.go`。
- 保护（不得修改/删除）：`testdata/`、`decode.go`、`parse.go`、`lex.go`、`error.go`、`meta.go`、`type_fields.go`、`type_toml.go`、`deprecated.go`、`doc.go`、`go.mod`、`.github/`、`cmd/`、`internal/`、`ossfuzz/`、`_example/`、既有测试文件。
- 禁止：删除/削弱测试；改测试语料/解码器/依赖/构建定义；从上游移植已完成修复；访问真实服务或推送上游。
- 平台：仅 `dev_sim`；每 5 分钟由 Agent 按原 task ID 查询，不用脚本轮询。
