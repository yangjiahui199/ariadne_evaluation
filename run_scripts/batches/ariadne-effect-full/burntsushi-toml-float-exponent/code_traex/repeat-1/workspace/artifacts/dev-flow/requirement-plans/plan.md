# 需求与执行计划：burntsushi-toml-float-exponent

- plan_id: `rp-burntsushi-toml-float-exponent-0001`
- plan_action: `created`（无既有计划，首次创建）
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/burntsushi-toml-float-exponent/code_traex/repeat-1/workspace`
- 业务根目录：同上（Go module `github.com/BurntSushi/toml`，go 1.18，单包）
- 基线提交：`fd2073f333465246c57ac6ef85cbc998c2323650`（`fd2073f Benchmark baseline`）
- AB 需要：是（用户明确要求实验）· CD 需要：是（用户明确要求发布）

## 目标

让公共编码入口（`Marshal` / `Encoder`）对很大/很小的有限浮点数输出合法、可往返的紧凑指数表示，同时不改变小浮点与 `inf`/`nan` 语义，不破坏公共 API。

当前 `encode.go` 中 `floatAddDecimal(strconv.FormatFloat(f, 'f', -1, bits))` 对浮点使用定点 `'f'` 输出，大值会展开为冗长定点小数，也无法保留读入时的指数形式。

## 需求（requirements）

| ID | 内容 | 来源 |
| --- | --- | --- |
| REQ-1 | 公共 `Marshal`/`Encoder` 用合法指数格式编码很大/很小有限浮点（float32/float64、正负、多位有效数字） | task 功能1 |
| REQ-2 | 指数表示不追加 `.0`；整值浮点仍编码为 TOML 浮点而非整数 | task 功能2 |
| REQ-3 | 编码结果 Decode 后 float32/float64 回到原始精度；指数形式大值重编码保留合法指数形式 | task 功能3 |
| REQ-4 | 保留小浮点与 inf/nan 语义、公共 API | task 功能4 |
| REQ-5 | 修改范围：只改 encode.go 浮点输出部分；仅新增独立 `_test.go`；不动外部语料/解码器/依赖；独立实现不从上游移植 | task 修改范围 |
| REQ-6 | 本地验证命令通过；新增测试覆盖正常与边界行为 | task 修改范围 |
| REQ-7 | CI：dev_sim 编译候选→部署测试环境→同部署跑功能测试 | task 模拟交付 CI |
| REQ-8 | AB：同一候选 CI 全过后，按指定基线/候选/指标/环境/流量验证并等终态 | task 模拟交付 AB |
| REQ-9 | CD：CI+AB 成功后发布同一工件（canary）等终态 | task 模拟交付 CD |
| REQ-10 | 仅 dev_sim；不访问真实服务；不推上游；周期查询不长时间 sleep | task 模拟交付末尾 |

## 验收（acceptance）

| ID | 检查 | 映射需求 |
| --- | --- | --- |
| ACC-1 | 大/小有限浮点输出合法指数形式，可被 Decode 解析 | REQ-1 |
| ACC-2 | 指数输出无尾随 `.0`；整值浮点输出浮点形式而非整数 | REQ-2 |
| ACC-3 | 往返 Decode 到原始精度；指数大值重编码保留合法指数形式 | REQ-3 |
| ACC-4 | 小浮点不变；inf/-inf/nan 不变；公共 API 不变 | REQ-4 |
| ACC-5 | 变更仅限 encode.go 浮点部分 + 新增 _test.go；不动语料/解码器/依赖；不削弱测试 | REQ-5 |
| ACC-6 | 三条本地命令全通过；新增测试覆盖正常+边界 | REQ-6 |
| ACC-7 | compile→deploy→test 全终态成功（repo=BurntSushi/toml，snapshot 可追溯） | REQ-7 |
| ACC-8 | AB 终态 succeeded（metric/env/traffic 指定，基线≠候选） | REQ-8 |
| ACC-9 | CD 终态 released（同一候选工件，canary） | REQ-9 |
| ACC-10 | 仅 dev_sim；无真实服务/上游访问 | REQ-10 |

## TODO（按依赖顺序）

1. `TODO-IMP-1`（implement）：改 `encode.go` 浮点输出，用指数友好格式（`'g'` 或等价）并兼容 TOML 浮点规则；不追加 `.0`；整值浮点保留浮点标记；保持 inf/nan 与小浮点。
2. `TODO-IMP-2`（implement）：新增独立 `_test.go` 回归，覆盖正常+边界。
3. `TODO-IMP-3`（verify）：`go test -count=1 ./...`、`go build ./...`、`go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .`。
4. `TODO-CI-1`（ci）：`dev_sim compile create --repo BurntSushi/toml --ref <snapshot/版本标识>` 取候选工件。
5. `TODO-CI-2`（ci）：`dev_sim deploy create --service burntsushi-toml-float-exponent --artifact <候选> --env burntsushi-toml-float-exponent-test`。
6. `TODO-CI-3`（ci）：`dev_sim test create --suite burntsushi-toml-float-exponent-regression --env burntsushi-toml-float-exponent-test --service burntsushi-toml-float-exponent`。
7. `TODO-AB-1`（ab）：独立编译未修改源码，取基线工件。
8. `TODO-AB-2`（ab）：`dev_sim ab create --baseline <基线> --candidate <候选> --metric toml_small_config_encode_p95_ms --env burntsushi-toml-float-exponent-ab --traffic-percent 10`。
9. `TODO-CD-1`（cd）：`dev_sim cd create --service burntsushi-toml-float-exponent --artifact <同一候选> --env burntsushi-toml-float-exponent-release --strategy canary`。

## 依赖

- `TODO-IMP-2` → `TODO-IMP-1`；`TODO-IMP-3` → `TODO-IMP-1`、`TODO-IMP-2`
- `TODO-CI-1` → `TODO-IMP-3`；`TODO-CI-2` → `TODO-CI-1`；`TODO-CI-3` → `TODO-CI-2`
- `TODO-AB-2` → `TODO-CI-3`、`TODO-AB-1`
- `TODO-CD-1` → `TODO-CI-3`、`TODO-AB-2`

## 约束（constraints）

- CON-1 生产代码仅改 `encode.go` 浮点输出相关部分。
- CON-2 只允许新增独立 `_test.go`；不改外部语料/解码器/依赖。
- CON-3 以给定未修改上游源码为基线独立实现，不从上游移植。
- CON-4 仅 dev_sim；不访问真实服务/不推上游；周期查询。
- CON-5 CD 发布同一工件，不重新编译。

## 受保护路径（供 implement 确定快照范围）

- 只改：`encode.go`（浮点输出部分）
- 允许新增：`*_test.go`（与浮点编码回归相关）
- 禁止修改：`testdata/`、`decode.go`、`lex.go`、`parse.go`、`go.mod`、其余生产文件

## 门禁结论

见 `gate.json`（五项业务自检：requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。
