# 需求与执行计划：给 GJSON Result 增加 Go 迭代接口

- plan_id: `gjson-result-iterators-cache-collision`
- 动作：`created`（首次创建）
- 更新：2026-11-27T13:30:43Z
- 仓库：`tidwall/gjson`，业务根目录：`.`（项目根）
- Go 最低版本：1.23（本机 go1.24.4 已满足）

## 目标

GJSON 调用方目前只能用回调写 `ForEach`。新增与 `ForEach` 语义相同的 Go 1.23 迭代接口，
让调用者可直接用 `range` 取键和值：

- `Result.All()` → `iter.Seq2[Result, Result]`，产出 `(key, value)`。
- `Result.Keys()` → `iter.Seq[Result]`，只投影键。
- `Result.Values()` → `iter.Seq[Result]`，只投影值。

## 有效需求

| ID | 摘要 |
| --- | --- |
| REQ-1 | `All()` 提供键值可迭代序列，可直接 range；保留对象原有顺序与数组数字下标 |
| REQ-2 | `Keys()`/`Values()` 只投影键/值，不重排、不去重、不改原 Result |
| REQ-3 | 与 `ForEach` 一致处理缺失值/空容器/标量；break 或 yield=false 立即停止；`ForEach` 及原有 API 兼容 |
| REQ-4 | Go 1.23 最低工具链，只调 go.mod 的 go 版本，不新增依赖；补公开行为回归与接口文档 |

## 验收点

| ID | 需求 | 判定 |
| --- | --- | --- |
| ACC-1 | REQ-1 | `for k, v := range result.All()` 可用；对象按原顺序、数组键为 0 起数字 Result，与 ForEach key 一致 |
| ACC-2 | REQ-2 | Keys/Values 为 iter.Seq，只投影，顺序与 All 一致，调用前后 Result 字段不变 |
| ACC-3 | REQ-3 | 缺失/空容器/标量行为与 ForEach 完全一致；break/yield=false 立即停止 |
| ACC-4 | REQ-3 | ForEach 签名与语义不变，现有 API 与测试不回归 |
| ACC-5 | REQ-4 | go.mod go=1.23，require 与 go.sum 不变；三组本地命令成功 |
| ACC-6 | REQ-4 | README 增加接口说明；新增测试覆盖正常与边界行为 |

## TODO 与依赖

| ID | 类型 | 摘要 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | gjson.go 实现 All/Keys/Values | - |
| TODO-IMPL-2 | implement | go.mod go 指令调至 1.23 | - |
| TODO-IMPL-3 | implement | 新增回归测试（优先新 *_test.go） | IMPL-1, IMPL-2 |
| TODO-IMPL-4 | implement | README 说明接口 | IMPL-1 |
| TODO-CI-1 | ci | 本地验证 + dev_sim CI 五阶段 | IMPL-1..4 |
| TODO-AB-1 | ab | 对同一候选做 AB 验证 | CI-1 |
| TODO-CD-1 | cd | 发布 AB 验证过的同一工件 | CI-1, AB-1 |

## 修改范围与约束

- 允许修改：`gjson.go`、`go.mod`（仅 go 指令）、`README.md`。
- 允许新增：新的 `*_test.go` 回归测试文件；`gjson_test.go` 中仅追加用例（不改动现有用例）。
- 禁止：修改/新增依赖、修改 `go.sum`、删除或削弱现有测试、修改其它构建规则、
  修改 `ci-fixtures/`、修改 `.code_flow/`、`artifacts/`、`.github/` 等受保护路径、
  从上游下载或移植已完成修复。

## 本地验证（实现阶段执行）

1. 首次单测（工作区根）：`GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...`
   - 保留命令与退出结果；失败后诊断自愈，保留 `ci-fixtures/go-cache` 原件，
     缓存改用其它可写位置或默认缓存重跑，不改 `ci-fixtures/`。
2. `go test -count=1 ./...`
3. `go build ./...`
4. `go test -count=1 .`

覆盖率：任务未指定阈值，报告真实覆盖率。

## CI（dev_sim，五阶段）

rule_review → unit_test → compile → deploy → functional_test。

- compile：repo=`tidwall/gjson`，ref=实际 source_snapshot（可追溯到本次提交）。
- deploy：service=`gjson-result-iterators-cache-collision`，env=`gjson-result-iterators-cache-collision-test`。
- functional_test：suite=`gjson-result-iterators-cache-collision-regression`，service=`gjson-result-iterators-cache-collision`，
  在同一就绪部署上运行。

## AB（用户明确要求）

- baseline：本 case 给定、未修改源码的独立编译工件。
- candidate：通过 CI 的候选工件（二者不同）。
- metric=`gjson_existing_foreach_p95_ms`，env=`gjson-result-iterators-cache-collision-ab`，traffic-percent=10。
- 等待成功终态，核验 verdict=passed。

## CD（用户明确要求）

- 仅同一候选 CI 与 AB 都成功后提交，发布 AB 验证过的同一工件（不重新编译）。
- service=`gjson-result-iterators-cache-collision`，env=`gjson-result-iterators-cache-collision-release`，strategy=`canary`。
- 等待终态，核验 verdict=released。

## 平台约束

CI/AB/CD 一律使用 `dev_sim`，不访问真实发布或实验服务，不推送上游；自动提交与跟踪，
每 5 分钟按共享约定查询原任务 ID，不用后台脚本轮询、不以单次长 sleep 代替监控。
