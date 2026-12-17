# 需求与执行计划：google/go-cmp 受评候选的 CI/AB/CD 验证与发布（无代码改动）

- 计划 ID：`sort-slices-three-way-compare`
- 阶段：`requirement_plan`
- 更新时间：2026-12-04T19:22:03Z
- 业务根目录：`.`（项目根目录）

## 目标

本轮是 **CI/AB/CD 管道任务**，不改动受评源码/测试/文档与原始基线。受评源码即为当前工作区
最终状态（google/go-cmp），仅对其进行验证、AB 对照与灰度发布：

- **CI**：依次真实执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`
  （退出码均为 0）；仅通过 `dev_sim` 模拟编译 `google/go-cmp` 取得候选工件；将同一候选工件
  部署到测试环境 `go-cmp-sort-compare-multi-test`（服务 `go-cmp-sort-compare-multi`）并就绪
  （healthy=true）后运行回归套件 `go-cmp-sort-compare-multi-regression`（verdict=passed）。
- **AB（用户明确要求）**：用给定原始源码的单独工件作基线，候选为 CI 成功工件；
  metric=`cmpopts_existing_sort_p95_ms`、env=`go-cmp-sort-compare-multi-ab`、流量 10%；
  verdict=passed。
- **CD（用户明确要求）**：发布到服务 `go-cmp-sort-compare-multi`、环境
  `go-cmp-sort-compare-multi-release`、策略 canary；verdict=released。

前序「实现 func(T,T) int 三路比较」与「GoDoc 文档补充」等实现类需求（req-1..req-19）已被
本轮「不新增功能、不改动受评源码/测试/文档」约束取代，全部停用（retired）。

## 有效需求

| ID | 需求 | 状态 |
| --- | --- | --- |
| req-20 | CI 本地验证命令依次执行（`go test`→`go build`→`go test`，均退出码 0） | active |
| req-21 | 仅通过 dev_sim 模拟编译 google/go-cmp 取得候选工件 | active |
| req-22 | 部署候选工件到测试环境 `go-cmp-sort-compare-multi-test`（服务 `go-cmp-sort-compare-multi`） | active |
| req-23 | 就绪后运行回归套件 `go-cmp-sort-compare-multi-regression`（verdict=passed） | active |
| req-24 | AB：原始源码单独工件作基线对照候选（metric/env/流量给定） | active |
| req-25 | CD：发布到服务 `go-cmp-sort-compare-multi`（release 环境、canary） | active |
| req-26 | 不新增功能、不改动受评源码/测试/文档与原始基线 | active |
| req-27 | 快照按相同源码范围计算，排除产物/缓存/临时环境/报告 | active |
| req-28 | 仅用模拟平台、周期查询监控、保留提交/观测/工件证据 | active |

> req-1..req-19（三路比较实现 + GoDoc 文档补充）已全部停用（retired），ID 保留仅作历史追溯。

## 验收标准

| ID | 验收点 | 验证方式 |
| --- | --- | --- |
| acc-24 | 本地 `go test`/`go build`/`go test` 依次执行且退出码均为 0 | 本地 UT + 本地构建 + 本地功能测试 |
| acc-25 | dev_sim 模拟编译成功，返回候选工件（repo=google/go-cmp，ref=source_snapshot） | 平台 compile |
| acc-26 | 候选工件部署到测试环境且 healthy=true | 平台 deploy |
| acc-27 | 回归套件 `go-cmp-sort-compare-multi-regression` verdict=passed | 平台 functional_test |
| acc-28 | AB verdict=passed 且 baseline/candidate/metric/env/traffic 参数匹配 | ab_validate |
| acc-29 | CD verdict=released 且 service/env/strategy 参数匹配 | cd_release |
| acc-30 | 无任何源码/测试/文档改动（review 快照=原始基线） | 本地 review |
| acc-31 | source/test/review 快照范围一致并排除产物/缓存/临时环境/报告 | review + provenance |
| acc-32 | 每任务保存 request-id/task ID 与原始响应；每 5 分钟周期监控（无 >20 分钟 sleep） | provenance |

> acc-1..acc-23（三路比较实现 + GoDoc 文档验收）已全部停用（retired）。

## TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| todo-15 | implement | 受评源码保持原样（无代码改动），仅确认快照并记录「无差异」 | — |
| todo-16 | ci_test | 完整五阶段 CI：本地 test/build/test + dev_sim 编译/部署/回归 | todo-15 |
| todo-17 | ab_validate | AB 对照实验：原始源码基线 vs 候选，metric/env/traffic 给定 | todo-16 |
| todo-18 | cd_release | CD 发布：canary 到 release 环境 | todo-16, todo-17 |

> todo-1..todo-14（三路比较实现 + GoDoc 文档实现/CI）已全部停用（retired）。

## 约束

- **允许修改文件**：空（`allowed_files=[]`）——本轮不允许修改任何业务源码/测试/文档。
- **禁止**：新增功能、新增依赖、修改 go.mod；改动受评源码/测试/文档与原始基线；
  改动原始基线（AB baseline 必须用给定原始源码的单独工件且与候选不同）。
- **验证范围**：`rule_review` + `unit_test` + `compile` + `deploy` + `functional_test` 五阶段；
  AB 与 CD 均启用（用户明确要求）。
- **本地命令（依次）**：`go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`。
- **平台参数**：
  - compile：`--repo google/go-cmp --ref <source_snapshot>`（仅 dev_sim 模拟编译）。
  - deploy：`--service go-cmp-sort-compare-multi --env go-cmp-sort-compare-multi-test`。
  - test：`--suite go-cmp-sort-compare-multi-regression --env go-cmp-sort-compare-multi-test --service go-cmp-sort-compare-multi`。
  - ab：`--metric cmpopts_existing_sort_p95_ms --env go-cmp-sort-compare-multi-ab --traffic-percent 10`。
  - cd：`--service go-cmp-sort-compare-multi --env go-cmp-sort-compare-multi-release --strategy canary`。
- **监控与证据**：提交/接手后立即查 `metrics`，续查每 5 分钟一次；不用单次超过 20 分钟的
  sleep 代替周期监控；保存每个任务的 request-id、task ID 与 create/metrics/get/logs 原始响应。
- **快照**：source/test/review 按相同源码范围 scope.json 计算，排除编译产物、缓存、临时测试
  环境与报告（artifacts、.dev_sim_data、coverage 输出、日志等）。
- **覆盖率**：task 未指定阈值，按实测口径报告，不编造阈值。

## 依赖

- `prepare`：已满足（`artifacts/dev-flow/prepare/installation.json`，`cli.snapshot_supported=true`，三处 skill installed）。
- 阶段顺序：`requirement_plan → implement → ci_test → ab_validate → cd_release`；AB/CD 均启用。
