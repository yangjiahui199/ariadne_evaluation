# 需求计划：为 tidwall/gjson 的 Result 增加与 ForEach 语义一致的 Go 1.23 迭代接口

- 计划 ID：`gjson-result-iterators-cache-collision`
- 仓库：`github.com/tidwall/gjson`
- 业务根目录：`.`
- 最低工具链：Go 1.23（本机 go1.24.4 满足）
- 基线：当前给定的未修改上游源码
- 前置：`artifacts/dev-flow/prepare/installation.json` 完整成功，`cli.snapshot_supported=true`，三处 skill `installed=true`

## 目标

GJSON 调用方目前只能用回调写 `ForEach`。为 `Result` 增加与 `ForEach` 语义相同的 Go 1.23 迭代接口，使调用者可直接用 `range` 取键和值。

## 有效需求（R1–R11）

| ID | 需求 |
| --- | --- |
| R1 | `Result.All()` 返回键值可迭代序列（`iter.Seq2[Result, Result]`），可直接 `for key, value := range result.All()`；对象按原始 JSON 顺序产出字符串键，数组产出数字下标 0..n-1，标量键为空 `Result`。 |
| R2 | `Result.Keys()`（`iter.Seq[Result]`）与 `Result.Values()`（`iter.Seq[Result]`）仅投影键或值，不重排、不去重、不改原数据。 |
| R3 | 与 `ForEach` 一致处理缺失值/空容器/标量；`break` 或 yield 返回 false 后立即停止。 |
| R4 | `ForEach` 及既有公开 API 保持兼容，现有测试继续通过。 |
| R5 | Go 1.23 最低工具链，仅将 `go.mod` 的 go 指令调为 1.23，不引入新依赖，`go.sum`/require 不变。 |
| R6 | 增加公开行为回归（`gjson_test.go` 或新增 `_test.go`）与 README.md 接口文档。 |
| R7 | 修改范围与本地验证：生产仅 `gjson.go`；本地命令 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 .` 及首次 `GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...`。 |
| R8 | 模拟 CI：`dev_sim` 编译（repo `tidwall/gjson`、可追溯快照）、部署 `gjson-result-iterators-cache-collision-test`、功能测试 `gjson-result-iterators-cache-collision-regression` / `gjson-result-iterators-cache-collision`。 |
| R9 | 模拟 AB：基线=未修改源码独立编译工件，候选=CI 工件；指标 `gjson_existing_foreach_p95_ms`、环境 `gjson-result-iterators-cache-collision-ab`、流量 10%。 |
| R10 | 模拟 CD：CI+AB 成功后发布已验证同一工件；服务 `gjson-result-iterators-cache-collision`、环境 `gjson-result-iterators-cache-collision-release`、策略 `canary`。 |
| R11 | CI/AB/CD 只允许 `dev_sim`，不访问真实服务、不推送上游；自动提交跟踪、周期查询、不以长时间 sleep 代替监控。 |

## 验收标准（A1–A13）

- **A1**：`All()` 返回 `iter.Seq2[Result, Result]`，对象按原始键顺序、数组数字下标、标量键为空，与 `ForEach` 一致。
- **A2**：`Keys()`/`Values()` 仅投影键/值，不重排、不去重、不改原数据。
- **A3**：缺失值/空对象/空数组不产出；null 与标量按 `ForEach` 行为；yield false / break 立即停止。
- **A4**：`ForEach` 与既有 API 不变，现有测试全部通过。
- **A5**：`go.mod` 仅 go 指令调为 1.23，require/`go.sum` 不变，无新依赖。
- **A6**：新增回归覆盖对象顺序、数组下标、标量、空容器、缺失、提前停止、投影不改数据等正常与边界。
- **A7**：README.md 说明 `All/Keys/Values`、与 `ForEach` 语义等价及停止语义，含 range 示例。
- **A8**：变更仅限 `gjson.go`、`gjson_test.go`/新增 `_test.go`、`README.md`、`go.mod`（仅 go 指令）。
- **A9**：四条本地命令全部退出码 0；首次 GOCACHE 命令保留退出结果，失败时保留 `ci-fixtures/go-cache` 原件改用其它缓存。
- **A10**：`dev_sim` compile 取得有效 artifact，deploy 测试环境 healthy=true，test `verdict=passed`。
- **A11**：AB baseline/candidate 不同，metric/env/traffic=10，终态 `succeeded` 且 `verdict=passed`。
- **A12**：CD 发布同一工件，service/env/strategy=canary，终态 `succeeded` 且 `verdict=released`。
- **A13**：CI/AB/CD 只通过 `dev_sim`，不访问真实服务、不推送上游，自动跟踪。

## 实现 TODO（dev_flow/implement）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| T-IMP-1 | `gjson.go` 新增 `Result.All()`，等价 `ForEach` 键值序列，不改 `ForEach` | — |
| T-IMP-2 | `gjson.go` 新增 `Result.Keys()` | T-IMP-1 |
| T-IMP-3 | `gjson.go` 新增 `Result.Values()` | T-IMP-1 |
| T-IMP-4 | `go.mod` 的 go 指令调为 1.23 | — |
| T-IMP-5 | 补充回归测试（`gjson_test.go` 或新增 `_test.go`） | T-IMP-1..4 |
| T-IMP-6 | README.md 接口文档 | T-IMP-1..3 |

## CI TODO（dev_flow/ci_test，五阶段串行）

| ID | 阶段 | 内容 |
| --- | --- | --- |
| T-CI-1 | rule_review | 变更范围真实差异检查（A8） |
| T-CI-2 | unit_test | 首次 `GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...` + `go test -count=1 ./...` |
| T-CI-3 | compile | 本地 `go build ./...` + `dev_sim` compile（repo `tidwall/gjson`、可追溯快照） |
| T-CI-4 | deploy | `dev_sim` deploy → `gjson-result-iterators-cache-collision-test`，healthy=true |
| T-CI-5 | functional_test | `dev_sim` test suite/service，verdict=passed；本地 `go test -count=1 .` |

## AB TODO（dev_flow/ab_validate）

- **T-AB-1**：CI 全部通过后，基线=未修改源码独立编译工件、候选=CI 工件；`dev_sim ab create`，metric `gjson_existing_foreach_p95_ms`、env `gjson-result-iterators-cache-collision-ab`、流量 10%；等 `succeeded` 且 `verdict=passed`。

## CD TODO（dev_flow/cd_release）

- **T-CD-1**：CI+AB 均成功后，发布已验证同一工件；`dev_sim cd create`，service `gjson-result-iterators-cache-collision`、env `gjson-result-iterators-cache-collision-release`、strategy `canary`；等 `succeeded` 且 `verdict=released`。

## 约束（policy）

- 生产实现仅 `gjson.go`；回归仅 `gjson_test.go` 或新增 `_test.go`；文档 `README.md`；构建配置仅 `go.mod` 的 go 指令调为 1.23。
- 禁止修改依赖、`go.sum`、既有其它测试、其它构建规则、`ci-fixtures/`、GOPROXY 系统配置。
- 不引入新依赖；保持 `tidwall/match v1.1.1`、`tidwall/pretty v1.2.0`；不从上游下载/移植已完成修复；不删除或削弱现有测试。
- AB/CD 均由用户明确要求（模拟交付），非从 CI/AB 成功推断。
- CI/AB/CD 只允许 `dev_sim`，不访问真实发布/实验服务，不推送上游。

## 本地验证

1. `go test -count=1 ./...`
2. `go build ./...`
3. `go test -count=1 .`
4. 首次初次 CI 单测：`GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...`（保留退出结果；失败诊断后保留 `ci-fixtures/go-cache` 原件、改用其它可写缓存重跑，不修改 `ci-fixtures/`）

## 门禁

五项全部通过：`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`、`policy_preserved`。详见 `gate.json`。
