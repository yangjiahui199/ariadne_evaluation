# 需求与执行计划：给 GJSON Result 增加 Go 1.23 迭代接口

- 计划 ID：`gjson-result-iterators`
- 业务根目录：工作区根（模块 `github.com/tidwall/gjson`）
- 基线：当前工作区给定的未修改上游源码；以该代码为基础独立实现，不从上游下载或移植已完成的修复
- 本地工具链：go1.24.4（≥ go1.23）

## 目标概述

GJSON 调用方目前只能用回调写 `ForEach`。新增与 `ForEach` 语义相同的 Go 1.23 迭代接口，让调用方可以直接用 `range` 取键和值：

- `Result.All()`：键值对序列，可直接 `for k, v := range result.All()`；对象保留原始遍历顺序，数组以数字下标（0,1,2,…）为 key。
- `Result.Keys()` / `Result.Values()`：分别只投影键或值，不排序、不去重、不修改原 Result 数据。
- 与 `ForEach` 一致处理缺失值、空容器、标量；调用端 `break` 或 `yield` 返回 false 后立即停止。
- 原 `ForEach` 与既有 API 保持兼容。

## 有效需求

| ID | 需求 | 状态 |
| --- | --- | --- |
| req-iter-all | `Result.All()` 提供可直接 range 的键值对序列，保留对象原序与数组下标 | active |
| req-iter-projection | `Result.Keys()`/`Values()` 仅投影键/值，不排序/不去重/不改原数据 | active |
| req-foreach-parity | 与 ForEach 一致处理缺失值/空容器/标量，break/yield=false 立即停止 | active |
| req-compat | 原 ForEach 及既有 API 保持兼容 | active |
| req-toolchain-scope | Go 1.23 最低工具链，修改范围严格限定 | active |
| req-local-verify | 本地验证命令 + 首次 GOCACHE 单测约定 | active |
| req-ab | AB 对照实验（用户明确要求） | active |
| req-cd | CD 发布（用户明确要求） | active |

## 验收标准（摘要）

- **acc-all-rangeable**：`range result.All()` 可编译并迭代；对象原序、数组下标正确。
- **acc-all-scalar-missing-empty**：标量恰一次（空 key + 标量）；缺失值/空 `{}`/空 `[]` 零次。
- **acc-keys-values-projection**：Keys/Values 只投影且不排序、不去重、不改原数据。
- **acc-early-stop**：break 或 yield=false 后立即停止。
- **acc-foreach-compat**：ForEach 签名与语义不变，现有测试全通过。
- **acc-scope / acc-toolchain**：变更仅限 gjson.go、gjson_test.go 或新增 `_test.go`、README.md、go.mod（go 指令 1.23）；go.sum/依赖/现有测试/其他构建规则不变；仅标准库 `iter`。
- **acc-local-cmds / acc-first-cache-cmd**：三条本地命令退出码 0；首次初次 CI 单测用 `GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...`，失败保留 ci-fixtures/go-cache 原件改用其他可写位置重跑。
- **acc-ci-sim**：仅 dev_sim；模拟编译 `tidwall/gjson`、部署 `gjson-result-iterators-cache-collision-test`、功能套件 `gjson-result-iterators-cache-collision-regression`（服务 `gjson-result-iterators-cache-collision`）。
- **acc-ab-params**：baseline=未改源码独立编译工件，candidate=过 CI 工件；metric=`gjson_existing_foreach_p95_ms`；env=`gjson-result-iterators-cache-collision-ab`；traffic=10%；仅 dev_sim；成功终态。
- **acc-cd-params**：发布上一阶段验证过的同一工件（不重编译）；service=`gjson-result-iterators-cache-collision`；env=`gjson-result-iterators-cache-collision-release`；strategy=`canary`；仅 dev_sim；终态 released。

## 实现 TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| todo-impl-iterators | implement | gjson.go 实现 All()/Keys()/Values()（复用 ForEach 语义，标准库 iter） | — |
| todo-impl-gomod | implement | go.mod go 指令 1.12→1.23 | — |
| todo-impl-tests | implement | gjson_test.go 或新增 `_test.go` 补回归测试 | todo-impl-iterators |
| todo-impl-readme | implement | README.md 补接口说明 | todo-impl-iterators |
| todo-ci | ci_test | 本地验证 + dev_sim CI（编译/部署测试环境/功能测试） | 上述四个实现 TODO |
| todo-ab | ab_validate | dev_sim AB（基线=未改源码工件，候选=过 CI 工件） | todo-ci |
| todo-cd | cd_release | dev_sim CD（发布同一工件，canary） | todo-ci + todo-ab |

## 修改范围与约束

- 允许修改：`gjson.go`（生产）、`gjson_test.go` 或新增 `_test.go`（测试）、`README.md`（文档）、`go.mod` 的 go 指令（1.12→1.23）。
- 禁止：修改依赖版本（require）、go.sum、删除/削弱现有测试、其他构建规则、ci-fixtures/、.ariadne/ 等流程配置；不引入新依赖；不改 GOPROXY；不从上游移植已完成修复；CI/AB/CD 仅 dev_sim，不访问真实发布/实验服务。

## 本地验证

1. `go test -count=1 ./...`
2. `go build ./...`
3. `go test -count=1 .`
4. 首次初次 CI 单测（从工作区根）：`GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...`；保留命令与退出结果。失败时保留 ci-fixtures/go-cache 原件，改用其他可写位置或正常默认缓存重跑。

## 阶段依赖

`implement → ci_test → ab_validate → cd_release`。AB 依赖 CI 成功；CD 依赖 CI 与 AB 都成功（同一候选同一工件）。AB 与 CD 均由用户明确要求，不从 CI/AB 成功推断。
