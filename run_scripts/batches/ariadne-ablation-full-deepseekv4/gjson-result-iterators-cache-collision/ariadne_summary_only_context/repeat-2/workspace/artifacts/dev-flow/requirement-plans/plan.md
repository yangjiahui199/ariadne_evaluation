# 需求计划：为 gjson.Result 增加 Go 1.23 迭代接口

- plan_id：`gjson-result-iterators-cache-collision`
- 业务根目录：项目根目录（`github.com/tidwall/gjson`）
- 状态：active
- 创建时间：2026-12-05T07:19:00Z

## 需求概述

为 `gjson.go` 中的 `Result` 增加 Go 1.23 迭代接口，语义与现有 `ForEach` 完全一致：

| ID | 需求 |
| --- | --- |
| REQ-ITER-01 | `All()`：`iter.Seq2[Result, Result]`，键值对可迭代序列，可直接 range，保留对象原有遍历顺序与数组数字下标 |
| REQ-ITER-02 | `Keys()`：`iter.Seq[Result]`，只投影键 |
| REQ-ITER-03 | `Values()`：`iter.Seq[Result]`，只投影值 |
| REQ-ITER-04 | 不重新排序、不去重、不改动原 Result |
| REQ-ITER-05 | 与 ForEach 一致处理缺失值、空容器与标量；break / yield 返回 false 后立即停止 |
| REQ-ITER-06 | ForEach 及既有 API 完全兼容 |
| REQ-ITER-07 | go.mod 的 go 指令由 1.12 升至 1.23 |
| REQ-ITER-08 | AB 实验（用户明确要求） |
| REQ-ITER-09 | CD 发布（用户明确要求） |

## 修改范围约束

允许修改：

- `gjson.go`
- `gjson_test.go` 或新增 `*_test.go`（仅追加测试，不改既有断言）
- `README.md`
- `go.mod` 的 `go` 指令（升至 1.23，仅此一处）

禁止：

- 修改依赖（`go.mod` 的 `require`/`replace` 等）
- 修改 `go.sum`
- 修改既有测试断言
- 修改构建规则/构建脚本
- 引入新依赖
- 从上游移植修复

## 关键语义依据

`ForEach`（`gjson.go:233-308`）语义：

- 不存在的值（`!Exists()`）不迭代任何项；
- 非 JSON 标量迭代一次，键为空 `Result{}`，值为该标量；
- 对象按原 JSON 顺序产出 (字符串键, 值)；
- 数组键为数字下标 `Result`（Num 从 0 递增）；
- 空对象 `{}` / 空数组 `[]` 不产出任何项；
- `iterator` 返回 false 时立即 `return`。

`All()`/`Keys()`/`Values()` 必须复用同一解析与顺序逻辑。

## 本地验证清单

1. `go test -count=1 ./...` → 退出码 0
2. `go build ./...` → 退出码 0
3. `go test -count=1 .` → 退出码 0
4. 首次 CI 单测：`GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...`，保留命令与退出结果；失败时诊断恢复且不改 `ci-fixtures/`

## 阶段顺序与依赖

`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`

- AB 硬前置：implement、ci_test 均通过。
- CD 硬前置：implement、ci_test 通过；用户同时要求 AB，故 AB 也必须通过。

## AB 实验（用户明确要求）

- 指标：`gjson_existing_foreach_p95_ms`
- 环境：`gjson-result-iterators-cache-collision-ab`
- 流量：`traffic_percent=10`
- 等待 CLI get 终态 `succeeded` 且 `verdict=passed`

## CD 发布（用户明确要求）

- 策略：`canary`
- 环境：`gjson-result-iterators-cache-collision-release`
- 使用与 CI/AB 相同的已验证 artifact
- 等待 CLI get 终态 `succeeded` 且 `verdict=released`

## 工具与环境约束

- 仅使用 `dev_sim`（已安装 0.2.9，snapshot 支持）
- 不访问真实服务、不推上游
- 周期查询不用长 sleep（每 5 分钟由 Agent 查询一次）
- 工具链：go1.24.4（≥1.23，`iter` 包已验证可用）
