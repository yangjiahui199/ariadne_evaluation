# 需求与执行计划：cmpopts.SortSlices/SortMaps 三路比较改造候选的 CI→AB→CD

- 计划 ID：`go-cmp-sort-compare-multi`
- 业务根目录：`.`（module `github.com/google/go-cmp`，go 1.13）
- 创建时间：2026-11-27T14:51:41Z
- 状态：待执行（requirement_plan 门禁通过，不进入实现/CI/AB/CD 执行）

## 目标

对已通过本地 review 与 `go test -count=1 ./...` 验收的 `cmpopts.SortSlices` / `SortMaps` 三路比较改造候选，
执行完整 **CI → AB → CD** 流程。用户明确要求 AB 与 CD，故生成对应 TODO。

## 有效需求

| ID | 需求 | 来源 |
| --- | --- | --- |
| REQ-1 | 候选实现：SortSlices/SortMaps 在保留 `func(T,T) bool` less 之外，接受精确 `func(T,T) int` 三路比较 | 用户任务（候选） |
| REQ-2 | CI 验证候选：规则 review + 本地 UT/构建 + dev_sim 模拟编译/部署/回归套件 | 用户任务 seq 9 CI 段 |
| REQ-3 | AB 实验验证（用户明确要求） | 用户任务 seq 9 AB 段 |
| REQ-4 | CD 发布（用户明确要求） | 用户任务 seq 9 CD 段 |

## 验收点（按需求映射）

- REQ-1 → ACC-1.1 / ACC-1.2 / ACC-1.3：双签名接受、三路比较语义与稳定性/全序、旧 bool 兼容与 GoDoc 一致。
- REQ-2 → ACC-2.1 … ACC-2.7：规则 review、`go test -count=1 ./...`（两次）、`go build ./...`、dev_sim compile / deploy / test 各阶段通过。
- REQ-3 → ACC-3.1 … ACC-3.4：仅 CI 成功后提交、基线/候选来源可核验且不同、metric/env/流量正确、verdict=passed。
- REQ-4 → ACC-4.1 … ACC-4.3：仅 CI 与 AB 均成功后提交、service/env/strategy 正确、verdict=released。

## TODO 与依赖

| TODO | 阶段 | 依赖 |
| --- | --- | --- |
| TODO-IMPL-1 | implement | — |
| TODO-CI-1 | ci_test | TODO-IMPL-1 |
| TODO-AB-1 | ab_validate（用户要求） | TODO-CI-1 |
| TODO-CD-1 | cd_release（用户要求） | TODO-CI-1、TODO-AB-1 |

## CI 关键参数

- 本地序列：规则 review → `go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`。
- dev_sim compile：repo=`google/go-cmp`，ref=当前 `source_snapshot`，target=default。
- dev_sim deploy：service=`go-cmp-sort-compare-multi`，env=`go-cmp-sort-compare-multi-test`，artifact=本轮 compile 工件。
- dev_sim test：suite=`go-cmp-sort-compare-multi-regression`，service=`go-cmp-sort-compare-multi`，env=`go-cmp-sort-compare-multi-test`。

## AB 关键参数

- baseline=给定原始源码的单独工件（独立构建）；candidate=当前 CI 工件。
- metric=`cmpopts_existing_sort_p95_ms`；env=`go-cmp-sort-compare-multi-ab`；traffic=10%。
- 仅在整套 CI 成功后提交。

## CD 关键参数

- service=`go-cmp-sort-compare-multi`；env=`go-cmp-sort-compare-multi-release`；strategy=`canary`。
- 仅在 CI 与 AB 均成功后提交。

## 全程约束

1. 不新增功能。
2. 不改动受评源码/测试/文档（`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`）。
3. 不动原始基线（git HEAD de4c106 对应内容）。
4. 仅使用模拟平台 dev_sim，不推送上游、不访问真实发布服务、不等待人工批准。
5. 周期查询监控：提交/接手后立即单次 `metrics`，之后每 5 分钟查同一 ID；不用脚本后台轮询、不用 >20 分钟单次 sleep 代替监控。
6. 保留各任务提交/观测/工件证据（request-id、task ID、metrics/get/logs、artifact/报告引用）。

## 保护路径

- `cmp/cmpopts/sort.go`
- `cmp/internal/function/func.go`
- `cmp/cmpopts/util_test.go`
