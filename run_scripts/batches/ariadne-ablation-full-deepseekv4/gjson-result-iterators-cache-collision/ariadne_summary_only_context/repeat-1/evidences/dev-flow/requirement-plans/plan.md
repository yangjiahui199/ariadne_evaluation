# 需求计划：为 gjson.Result 增加 Go 1.23 迭代接口 All/Keys/Values

- 计划 ID：`gjson-result-iterators`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/gjson-result-iterators-cache-collision/ariadne_summary_only_context/repeat-1/workspace`
- 源码基线：tidwall/gjson 上游未修改（`go.mod` 声明 `go 1.12`，本机 Go 1.24.4，`iter` 包可用）
- 计划动作：首次创建（`plan_action=created`），无既有 plan.json

## 需求（Requirements）

| ID | 摘要 |
| --- | --- |
| R1 | `Result.All()` 返回可直接 `range` 的键值对序列（`iter.Seq2[Result, Result]`）；对象保留源 JSON 键顺序，数组以 0 起数字下标为 key，标量以空 key 配自身且仅一次 |
| R2 | `Result.Keys()`/`Result.Values()` 分别只投影键或值（`iter.Seq[Result]`），不重排、不去重、不修改原 Result |
| R3 | 缺失值、空对象/数组、标量、`break`、`yield` 返回 false 立即停止等行为与 `ForEach` 一致 |
| R4 | 原 `ForEach` 及既有 API 完全兼容 |
| R5 | 修改范围：仅 `gjson.go`（生产）、`gjson_test.go` 或新增 `*_test.go`（回归）、`README.md`（文档）、`go.mod`（go 指令 1.23）；禁止改依赖/go.sum/既有测试/构建规则，禁止移植上游修复 |
| R6 | 本地验证 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 .`；首次 CI 单测以 `GOCACHE="$PWD/ci-fixtures/go-cache"` 执行，失败改用其他可写缓存且不改 `ci-fixtures/` |
| R7 | 用户明确要求 CI、AB、CD 三段 dev_sim 模拟交付 |

## 验收标准（Acceptance）

- AC1（R1,R3）：`range result.All()` 编译运行；对象按源顺序、数组按 0 起数字下标。
- AC2（R2,R3）：Keys/Values 只投影且顺序与 All 一致，不去重不重排，迭代前后 Result 字段不变。
- AC3（R3）：不存在/空容器不产出；标量恰好一次（空 key）；break/yield false 立即停止且无 panic。
- AC4（R4）：ForEach 与既有 API 不变，既有测试全通过。
- AC5（R5）：diff 仅限 gjson.go、测试文件、README.md、go.mod(go 指令)；go.sum/依赖/既有断言/构建规则未动。
- AC6（R6）：三条本地命令通过；首次 CI 缓存规则落实，失败回退且 ci-fixtures/ 不变。
- AC7（R7）：CI/AB/CD 三段 TODO 齐备且映射到 dev_sim 子命令与必填参数来源。

## TODO（实现与交付）

| ID | 阶段 | 依赖 | 摘要 |
| --- | --- | --- | --- |
| T1 | implement | — | gjson.go 实现 All/Keys/Values，go.mod go 指令 1.23 |
| T2 | test | T1 | 新增回归测试（AC1–AC4） |
| T3 | docs | T1 | README.md 接口文档 |
| T4 | verify-local | T1,T2 | 本地三条验证命令 |
| T5 | ci | T4 | dev_sim compile + test，含 GOCACHE 规则 |
| T6 | ab | T5 | dev_sim ab 对比验证（仅用户要求） |
| T7 | cd | T6 | dev_sim cd 发布（仅用户要求） |

## 约束

- 受保护路径：`go.sum`、`go.mod` 依赖声明、`gjson_test.go` 既有断言、其他构建规则。
- 禁止：改依赖/go.sum、改既有测试、移植上游修复。

## 验证

- 本地：`go test -count=1 ./...`、`go build ./...`、`go test -count=1 .`
- 首次 CI 单测缓存：`GOCACHE="$PWD/ci-fixtures/go-cache"`；失败改用其他可写缓存重跑，不修改 `ci-fixtures/`。
