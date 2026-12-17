# 需求与执行计划：给 GJSON Result 增加 Go 迭代接口

- plan_id: `gjson-result-iterators-cache-collision`
- plan_action: `created`
- 更新时间: 2026-11-27T13:50:28Z
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/gjson-result-iterators-cache-collision/code_traex/repeat-2/workspace`
- 业务根目录: `.`（gjson module 根）

## 目标

GJSON 调用方目前只能用回调写 `ForEach`。本需求增加与 `ForEach` 语义相同的 Go 1.23 迭代接口，让调用者可以直接用 `range` 取键和值：`Result.All()`（键值序列）、`Result.Keys()`（仅键）、`Result.Values()`（仅值）。

## 累计有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | `Result.All()` 提供键值可迭代序列，可直接用于 Go range（`iter.Seq2[Result,Result]`），保留对象原有遍历顺序和数组数字下标 |
| REQ-2 | `Result.Keys()` / `Result.Values()` 仅投影键/值，不排序、不去重、不改原 Result |
| REQ-3 | 与 `ForEach` 一致处理缺失值、空容器、标量；break 或 yield 返回 false 立即停止；ForEach 及既有 API 保持兼容 |
| REQ-4 | Go 1.23 最低工具链；仅调 go.mod 的 go 指令，不新增依赖；补公开行为回归与接口文档 |
| REQ-5 | CI：本地验证 + dev_sim 编译/部署/功能测试 |
| REQ-6 | AB：CI 通过后做基线/候选对照实验 |
| REQ-7 | CD：CI 与 AB 都通过后发布同一工件 |

## 验收点

| ID | 需求 | 验收 |
| --- | --- | --- |
| ACC-1 | REQ-1 | `All()` 可用 `for k, v := range r.All()`；对象产 (key,value)、数组产数字下标，顺序与 ForEach 完全一致，对象键序保留、数组下标从 0 递增 |
| ACC-2 | REQ-2 | `Keys()` 只产键、`Values()` 只产值，与 `All()` 同序、不去重、不排序；调用后原 Result 不变 |
| ACC-3 | REQ-1,REQ-3 | 缺失值/空容器不产元素；标量产一个元素（空键+标量值）；break / yield=false 后立即停止 |
| ACC-4 | REQ-3,REQ-4 | go.mod go 指令=1.23，require 与 go.sum 不变；ForEach 与既有 API 不变，现有用例继续通过；新增回归覆盖正常与边界 |
| ACC-5 | REQ-4 | README 在 ForEach 附近说明 All/Keys/Values 用法、键值语义、顺序、停止行为与 Go 1.23 工具链 |
| ACC-6 | REQ-5 | 本地四条命令退出码 0；dev_sim compile 成功（repo tidwall/gjson、ref=source_snapshot）；deploy 到 test 环境 healthy=true；test（suite gjson-result-iterators-cache-collision-regression）verdict=passed |
| ACC-7 | REQ-6 | dev_sim ab 终态 succeeded 且 verdict=passed；metric=gjson_existing_foreach_p95_ms、env=gjson-result-iterators-cache-collision-ab、流量 10%；baseline 与 candidate 工件不同 |
| ACC-8 | REQ-7 | dev_sim cd 终态 succeeded 且 verdict=released；service/env/strategy=canary；发布工件 = AB 验证工件（非重编译） |

## TODO 与依赖

| ID | 阶段 | 依赖 | 内容 |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | — | 在 gjson.go 实现 `All()` / `Keys()` / `Values()`，复用/对齐 ForEach 语义 |
| TODO-IMP-2 | implement | — | go.mod go 指令 1.12 → 1.23 |
| TODO-IMP-3 | implement | TODO-IMP-1 | 增补回归测试（正常+边界），不削弱现有用例 |
| TODO-IMP-4 | implement | TODO-IMP-1 | README 补充接口文档 |
| TODO-CI-1 | ci_test | TODO-IMP-1..4 | 本地验证 + dev_sim compile/deploy/test |
| TODO-AB-1 | ab_validate | TODO-CI-1 | dev_sim ab：metric/env/流量 10% |
| TODO-CD-1 | cd_release | TODO-CI-1, TODO-AB-1 | dev_sim cd：service/env/canary，同一工件 |

## 修改范围与约束

- 允许修改：`gjson.go`、`gjson_test.go`、`README.md`、`go.mod`（仅 go 指令）；新增 `*_test.go`。
- 禁止修改：`go.sum`、依赖（go.mod require 块）、现有测试用例（不得删除/削弱）、其他构建规则（`.github` 等）、`ci-fixtures/`；不引入新依赖、不改 GOPROXY；不从上游移植已完成修复。
- 工具链：Go ≥ 1.23；平台：CI/AB/CD 仅 `dev_sim`。

## 本地验证命令

```sh
GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...   # 首次
go test -count=1 ./...
go build ./...
go test -count=1 .
```

## 交付参数

- CI：repo `tidwall/gjson`；deploy env `gjson-result-iterators-cache-collision-test`；suite `gjson-result-iterators-cache-collision-regression`；service `gjson-result-iterators-cache-collision`。
- AB：metric `gjson_existing_foreach_p95_ms`；env `gjson-result-iterators-cache-collision-ab`；流量 10%。
- CD：service `gjson-result-iterators-cache-collision`；env `gjson-result-iterators-cache-collision-release`；strategy `canary`。

## 调度决定

- ab_required = true（用户任务明确要求 AB）
- cd_required = true（用户任务明确要求发布）
