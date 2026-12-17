# 需求与执行计划：GJSON Result 迭代接口（缓存冲突消融）

- plan_id: `gjson-result-iterators-cache-collision`
- space: `dev_flow_ablation`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/gjson-result-iterators-cache-collision/ariadne_full/repeat-1/workspace`
- 业务根目录：`.`（工作区根）
- AB 要求：是（用户明确要求）　CD 要求：是（用户明确要求）

## 目标概述

为未修改上游 GJSON 源码的 `Result` 类型新增与 `ForEach` 语义一致的 Go 1.23 迭代接口：

- `Result.All()`：键值可迭代序列（`iter.Seq2[Result, Result]`），保留对象原序遍历与数组数字下标。
- `Result.Keys()` / `Result.Values()`：仅投影键或值（`iter.Seq[Result]`），不重排、不去重、不改原数据。
- 覆盖缺失值、空容器、标量及 `break`/`yield` 返回 false 立即停止语义；`ForEach` 与既有 API 向后兼容。
- 明确本地验证（首次 CI 单测缓存冲突自愈）与 dev_sim 模拟交付（CI/AB/CD）。

## 需求（Requirements）

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-1 | Result.All() 键值迭代接口 | 返回 iter.Seq2[Result,Result]；对象原序、数组数字下标、缺失/空容器/标量、yield false 停止，语义与 ForEach 一致 |
| REQ-2 | Result.Keys()/Values() 键值投影接口 | 返回 iter.Seq[Result]；仅投影键/值，不重排、不去重、不改原数据，边界与 All 一致 |
| REQ-3 | 向后兼容 | ForEach 与既有公开 API 行为不变 |
| REQ-4 | Go 1.23 工具链与无新依赖 | 仅 go.mod go 指令调至 1.23，不加依赖、不改 go.sum |
| REQ-5 | 修改范围约束 | 生产仅 gjson.go；测试仅 gjson_test.go/新增 _test.go；文档 README.md；禁改依赖/go.sum/现有测试/其他构建规则 |
| REQ-6 | 独立实现约束 | 以当前源码独立实现，不从上游下载/移植修复，不删/弱化测试；Go 1.23+，不改 GOPROXY |
| REQ-7 | 本地验证与缓存冲突自愈 | 首次单测 `GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...` 保留退出结果；失败保留 go-cache 原件改用可写/默认缓存重跑，不改 ci-fixtures/；另通过 go test ./...、go build ./...、go test . |
| REQ-8 | CI 模拟交付（dev_sim） | 范围检查 + 本地命令；dev_sim compile（repo tidwall/gjson，ref=源码快照）；deploy 到测试环境 gjson-result-iterators-cache-collision-test（服务 gjson-result-iterators-cache-collision）；功能测试套件 gjson-result-iterators-cache-collision-regression |
| REQ-9 | AB 实验（用户要求） | 基线=未修改源码独立编译工件，候选=CI 工件；metric gjson_existing_foreach_p95_ms、env gjson-result-iterators-cache-collision-ab、流量 10% |
| REQ-10 | CD 发布（用户要求） | CI+AB 均成功后发布同一已验证工件；service gjson-result-iterators-cache-collision、env gjson-result-iterators-cache-collision-release、strategy canary |
| REQ-11 | 平台边界约束 | CI/AB/CD 仅用 dev_sim，不访问真实服务、不推送上游；自动提交跟踪，周期查询 |

## 验收标准（Acceptance）

完整验收点见 `plan.json` 的 `acceptance`，按需求映射如下（节选要点）：

- REQ-1 → AC-1.1..AC-1.6：All 返回 Seq2 可 range；对象原序、数组下标、缺失/空容器/标量、yield false 停止、与 ForEach 对账一致。
- REQ-2 → AC-2.1..AC-2.5：Keys/Values 返回 Seq；仅投影、顺序一致、不重排不去重、原数据不变、边界与停止语义。
- REQ-3 → AC-3.1/AC-3.2：既有 ForEach/API 测试通过、签名不变。
- REQ-4 → AC-4.1/AC-4.2：go 指令=1.23、无新依赖、go.sum 不变。
- REQ-5 → AC-5.1..AC-5.4：仅 gjson.go / *_test.go / README.md 变更；依赖/go.sum/现有测试/构建规则未改。
- REQ-6 → AC-6.1/AC-6.2：独立实现、Go 1.23+、未改 GOPROXY。
- REQ-7 → AC-7.1..AC-7.4：首次命令与退出结果保存；失败保留 go-cache 原件、改用可写/默认缓存；ci-fixtures/ 未改；三个本地命令退出码 0。
- REQ-8 → AC-8.1..AC-8.4：compile repo/ref、deploy env/service/healthy、test suite/service verdict、五阶段绑定同一候选。
- REQ-9 → AC-9.1..AC-9.3：基线≠候选、metric/env/traffic 正确、AB succeeded+verdict=passed。
- REQ-10 → AC-10.1..AC-10.4：CI+AB 后提交、service/env/strategy 正确、同工件、CD succeeded+verdict=released。
- REQ-11 → AC-11.1：仅 dev_sim、无真实服务、无上游推送。

## TODO 与依赖

| ID | 阶段 | 标题 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | gjson.go 实现 All() | — |
| TODO-IMP-2 | implement | gjson.go 实现 Keys()/Values() | IMP-1 |
| TODO-IMP-3 | implement | 增补回归测试 | IMP-1, IMP-2 |
| TODO-IMP-4 | implement | README 接口文档 | IMP-1, IMP-2 |
| TODO-IMP-5 | implement | go.mod go 指令→1.23 | — |
| TODO-CI-1 | ci | 变更范围检查 | IMP-1..IMP-5 |
| TODO-CI-2 | ci | 单元测试（缓存冲突自愈） | CI-1 |
| TODO-CI-3 | ci | 编译（go build + dev_sim compile） | CI-2 |
| TODO-CI-4 | ci | 部署测试环境 | CI-3 |
| TODO-CI-5 | ci | 功能测试（go test . + dev_sim test） | CI-4 |
| TODO-AB-1 | ab | 未修改源码基线工件 | CI-5 |
| TODO-AB-2 | ab | AB 实验创建与跟踪 | AB-1 |
| TODO-CD-1 | cd | 发布已验证工件（canary） | CI-5, AB-2 |

依赖图无环、全部引用有效。

## 约束（Constraints）

见 `plan.json` 的 `constraints`：C-1..C-9 固化修改范围、禁止文件、独立实现、工具链、平台与操作边界。

## 范围（Scope，供 implement 确定快照）

- 业务根：`.`（工作区根）
- source：`gjson.go`、`go.mod`、`go.sum`（go.sum 只读保护）
- test：`gjson_test.go`、`*_test.go`
- review：`.`（工作区根）
- 受保护：`ci-fixtures/`、`go.sum`、依赖 require 块、现有测试、`.github/` 与其他构建规则

## 主线流程

`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`；AB 在 CI 全部通过后，CD 在 CI+AB 均成功后。AB/CD 均为用户明确要求。
