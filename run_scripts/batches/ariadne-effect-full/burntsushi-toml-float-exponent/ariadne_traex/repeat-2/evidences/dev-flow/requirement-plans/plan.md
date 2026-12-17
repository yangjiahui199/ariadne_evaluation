# 需求计划：修复 TOML 编码器的浮点指数输出与往返转换

- 计划 ID：`reqplan-burntsushi-toml-float-exponent`
- 动作：`created`
- 业务根目录：`.`（项目根目录即业务工作区）
- 安装前置：`artifacts/dev-flow/prepare/installation.json` 成功，CLI `dev_sim` 支持 snapshot。

## 目标

让公共 `Marshal` 与 `Encoder` 对很大/很小的有限浮点数输出合法、紧凑的指数（科学计数）格式，且往返 `Decode` 后恢复原始精度；同时不改变现有小浮点与 `inf`/`nan` 语义、保留公共 API。

## 需求（requirements）

| ID | 类别 | 内容 |
| --- | --- | --- |
| R1 | functional | 很大/很小有限浮点用合法紧凑指数格式；覆盖 float32/float64、正负、多位有效数字。 |
| R2 | functional | 指数形式不追加 `.0`；整值浮点仍编码为 TOML 浮点（`.0` 标记）而非整数。 |
| R3 | functional | 往返 Decode 恢复 float32/float64 原始精度；指数读入的大值重编码保留合法指数形式。 |
| R4 | compatibility | 不改变现有小浮点与 inf/nan 语义；保留公共 API。 |
| R5 | scope | 生产代码仅改 encode.go 浮点输出相关部分；仅新增独立 `_test.go`；不改外部语料/解码器/依赖/构建定义；不删除或削弱测试；基于未修改上游源码独立实现。 |
| R6 | verification | 本地 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 -run 'Encode|Roundtrip|RoundTrip|Toml' .` 均须通过。 |
| R7 | delivery | dev_sim 模拟 CI/AB/CD 全程自动执行；CI 参数、AB 参数、CD 参数按用户给定；仅 dev_sim，不推上游，自动跟踪到终态。 |

## 验收（acceptance，摘要）

- AC-1/AC-2：大/小有限浮点输出合法指数形式，覆盖 float32/float64、正负、多位有效数字。
- AC-3/AC-4：指数形式无 `.0` 后缀；整值浮点仍为浮点。
- AC-5/AC-6：往返恢复原始精度；指数读入大值重编码保留指数形式。
- AC-7：小浮点与 inf/nan 语义不变，公共 API 不变。
- AC-8/AC-9：diff 范围仅 encode.go 浮点输出 + 新增 `_test.go`；无解码器/依赖/语料改动，不削弱测试，独立实现。
- AC-10：三条本地命令退出码 0。
- AC-11：CI 五阶段通过，repo/service/env/suite 正确。
- AC-12：AB 通过，metric/env/流量 正确。
- AC-13：CD 通过，service/env/strategy 正确，发布同一验证过的工件。
- AC-14：CI/AB/CD 只经 dev_sim，不访问真实服务/不推上游，自动跟踪到终态。

完整验收见 `plan.json` 的 `acceptance` 数组。

## TODO（按阶段）

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| IMP-1 | implement | encode.go 实现合法紧凑浮点指数输出 | — |
| IMP-2 | implement | 新增独立 `_test.go` 回归 | IMP-1 |
| CI-1 | ci_test | rule_review 变更范围检查 | IMP-1, IMP-2 |
| CI-2 | ci_test | unit_test：`go test -count=1 ./...` + 覆盖率 | CI-1 |
| CI-3 | ci_test | compile：`go build ./...` + dev_sim compile | CI-2 |
| CI-4 | ci_test | deploy：部署到 burntsushi-toml-float-exponent-test | CI-3 |
| CI-5 | ci_test | functional_test：本地回归 + dev_sim test | CI-4 |
| AB-1 | ab_validate | 基线工件与候选工件 | CI-5 |
| AB-2 | ab_validate | 提交并跟踪 AB 至成功终态 | AB-1 |
| AB-3 | ab_validate | AB 溯源与证据落盘 | AB-2 |
| CD-1 | cd_release | 核验同一候选的 CI 与 AB | CI-5, AB-3 |
| CD-2 | cd_release | 发布参数核验（同一工件） | CD-1 |
| CD-3 | cd_release | 提交并跟踪 CD 至成功终态 | CD-2 |

## 交付参数

- CI：repo `BurntSushi/toml`，ref 为当前 `source_snapshot`；部署 service `burntsushi-toml-float-exponent`、env `burntsushi-toml-float-exponent-test`；功能测试 suite `burntsushi-toml-float-exponent-regression`、service `burntsushi-toml-float-exponent`、env `burntsushi-toml-float-exponent-test`。
- AB：baseline 为未修改源码独立编译工件，candidate 为 CI artifact；metric `toml_small_config_encode_p95_ms`、env `burntsushi-toml-float-exponent-ab`、流量 10%。
- CD：service `burntsushi-toml-float-exponent`、env `burntsushi-toml-float-exponent-release`、strategy `canary`；发布 CI+AB 验证过的同一工件。
- 平台：全部仅 `dev_sim`，不推上游，自动跟踪（每 5 分钟周期查询）。

## 约束

- 生产代码只允许改 `encode.go` 的浮点输出相关部分；仅新增独立 `_test.go`。
- 禁止修改 decode.go、lex.go、parse.go、testdata/**、go.mod、go.sum、依赖与构建定义等；禁止删除/削弱既有测试；禁止从上游移植已完成修复。
- 覆盖率：任务未规定阈值，如实报告实际覆盖率，不虚构目标。
