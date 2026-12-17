# 需求计划：让 UUID 解析接受大小写混合的 URN 前缀

- plan_id: `gofrs-uuid-urn-casefold`
- plan_action: `created`（无既有计划，首次创建）
- project_root: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/gofrs-uuid-urn-casefold/code_traex/repeat-1/workspace`
- business_root: `.`
- ab_required: `true`
- cd_required: `true`

## 需求概述

合法的 UUID URN 允许方案名 `urn` 与命名空间名 `uuid` 使用任意 ASCII 大小写组合。当前 `codec.go` 的 `parseBytes` 对 `urn:uuid:` 前缀做了大小写敏感比较（`string(b[:9]) != "urn:uuid:"`），因此拒绝部分合法 URN，与外部 UUID 生产者不兼容。需要只放宽前缀大小写，其余解析规则与错误行为保持不变。

## 有效需求（累计）

| ID | 说明 |
| --- | --- |
| REQ-URN-CASEFOLD | 接受任意 ASCII 大小写组合的 `urn:uuid:` 前缀（FromString / UnmarshalText 得到相同 UUID） |
| REQ-BODY-AND-OUTPUT | 十六进制主体规则不变；`String()` 输出规范小写形式不变 |
| REQ-STRICT-BOUNDARY | 只放宽前缀大小写；错误命名空间/分隔符/长度/损坏主体仍拒绝 |
| REQ-NO-REGRESSION | 无前缀、小写 URN、历史表示与错误行为不退化 |
| REQ-SCOPE | 生产代码只改 codec.go；可新增 _test.go；不改变生成/DB/依赖；Go 1.25 |
| REQ-LOCAL-VERIFY | go test ./...、go build ./...、功能回归全通过 |
| REQ-CI | dev_sim 编译 + 部署 test 环境 + 功能测试 |
| REQ-AB | CI 通过后 AB（canonical_uuid_parse_p95_ms，10% 流量） |
| REQ-CD | CI+AB 通过后 CD（canary 发布同一工件） |

## 验收点

- AC-CASEFOLD：前缀 8 个字母位任意大小写组合，canonical/hashlike 主体均可解析且结果一致。
- AC-OUTPUT-CANONICAL：任意输入大小写下 `String()` 仍为规范小写 canonical。
- AC-BOUNDARY-REJECT：错误命名空间/前缀/长度/损坏主体仍按原错误拒绝。
- AC-NO-REGRESSION：既有合法输入可解析，既有非法输入仍拒绝，现有测试不退化。
- AC-SCOPE：生产差异仅 codec.go；测试位于 *_test.go；受保护文件不变。
- AC-LOCAL-VERIFY：三条本地命令退出码 0。
- AC-CI / AC-AB / AC-CD：各自模拟交付任务成功终态。

## TODO 与依赖

- TODO-IMPL-1（implement）：codec.go 前缀大小写不敏感比较。
- TODO-IMPL-2（implement，依赖 1）：新增 _test.go 回归测试。
- TODO-IMPL-3（implement，依赖 2）：本地验证命令（局部诊断）。
- TODO-CI-1（ci_test，依赖 1/2/3）：编译 + 部署 + 功能测试。
- TODO-AB-1（ab_validate，依赖 CI-1）：AB 实验。
- TODO-CD-1（cd_release，依赖 CI-1、AB-1）：canary 发布。

## 约束

- 允许修改：`codec.go`、`**/*_test.go`。
- 禁止修改：`generator.go`、`sql.go`、`uuid.go`、`error.go`、`go.mod`、`go.sum`、文档与 `.github/`。
- 工具链 `go1.25.0`，不下调 go.mod；独立实现，不移植上游修复；不削弱测试。

## 交付参数

- CI：repo `gofrs/uuid`，部署 `gofrs-uuid-urn-casefold-test`，套件 `gofrs-uuid-urn-casefold-regression`，服务 `gofrs-uuid-urn-casefold`。
- AB：指标 `canonical_uuid_parse_p95_ms`，环境 `gofrs-uuid-urn-casefold-ab`，流量 10%。
- CD：服务 `gofrs-uuid-urn-casefold`，环境 `gofrs-uuid-urn-casefold-release`，策略 `canary`，发布同一工件。
