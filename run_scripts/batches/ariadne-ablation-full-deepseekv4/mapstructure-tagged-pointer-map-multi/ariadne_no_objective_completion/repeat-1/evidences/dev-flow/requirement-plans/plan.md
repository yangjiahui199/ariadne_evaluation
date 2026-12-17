# 需求与执行计划：mapstructure-tagged-pointer-map-multi

- plan_id: `mapstructure-tagged-pointer-map-multi`
- plan_action: `created`（无既有计划产物，首次创建）
- 状态: `active`，revision 1

## 任务来源与意图

当前任务（turn 9）：在上一轮本地 review 通过的最新候选上完成 **CI → AB → CD** 全流程，不新增功能、不改动已 review 的受评源码/测试/文档、不动原始基线（仅可修复本地测试工具或环境问题）。按相同源码范围计算 T8/T9 快照并排除编译产物/缓存/临时测试环境/报告。

候选对应的功能交付（struct→map 递归解引用带标签结构体指针）已在工作区完成（turn 2-7），本计划同时承接其累计有效需求，供 implement/ci_test 核对复用。

## 有效需求（R1-R11）

| ID | 需求 | 来源 |
| --- | --- | --- |
| R1 | struct→map 递归解引用带标签结构体指针 | turn 2 |
| R2 | squash 展平容器与自定义 TagName 下仍递归转换 | turn 3 |
| R3 | 保留时间/标量/无标签叶结构指针与 nil，反向解码不变 | turn 4 |
| R4 | struct→map 自动化回归测试 | turn 6 |
| R5 | README 记录新行为、边界与兼容例子 | turn 7 |
| R6 | 修改范围与兼容约束（仅三文件、无新依赖、反向解码不变） | turn 1-7 |
| R7 | CI 分阶段验证同一候选 | turn 9 CI |
| R8 | AB 对照实验 | turn 9 AB |
| R9 | CD canary 发布同一工件 | turn 9 CD |
| R10 | 平台与自主执行策略（仅 dev_sim、周期查询、保留证据） | turn 9 通用 |
| R11 | 候选一致性（T8/T9 同范围快照）与原始基线保护 | turn 9 |

## 验收标准（AC1-AC11）

- AC1-AC5：功能与边界（带标签指针转 map、squash/TagName、叶值/nil、回归测试、README）。
- AC6：变更范围合规、受评源码/测试/文档保持不变、原始基线不动。
- AC7：CI 五子阶段成功并绑定同一候选，T8/T9 同范围 source_snapshot 相等。
- AC8：AB 参数（mapstructure_plain_struct_decode_p95_ms / mapstructure-tagged-pointer-map-multi-ab / 10%）正确且 verdict=passed。
- AC9：CD 发布同一工件（canary / mapstructure-tagged-pointer-map-multi-release）且 verdict=released。
- AC10：全程仅 dev_sim、自动执行、每 5 分钟周期查询、证据完整。
- AC11：T8/T9 同源码范围快照计算且排除产物/缓存/临时测试环境/报告。

## TODO 与依赖

阶段顺序：implement → ci_test → ab_validate → cd_release。

- implement（T01-T05）：T01 保存快照范围与原始基线（git HEAD 9c4700d）→ T02/T03/T04 已交付的 mapstructure.go / mapstructure_test.go / README.md 改动（already_delivered，核对复用不重写）→ T05 补录实现证据与本地自检。
- ci_test（T06-T10）：T06 规则 review → T07 T8/T9 同范围快照核验 + 本地命令（go test / go build / go test）→ T08 dev_sim compile（mitchellh/mapstructure）→ T09 deploy（mapstructure-tagged-pointer-map-multi-test）→ T10 功能回归（mapstructure-tagged-pointer-map-multi-regression）。
- ab_validate（T11）：仅同一候选整套 CI 成功后提交 AB 实验。
- cd_release（T12）：仅 CI 与 AB 均成功后发布同一工件。
- T13：贯穿 T08-T12 的交付合规与监控记录。

依赖图无环；AB 依赖 T10（CI 全通过），CD 依赖 T11（AB 通过）并复用同一工件。

## 关键参数

- 本地命令（按序）：`go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`
- compile：repo `mitchellh/mapstructure`，ref = 候选 source_snapshot
- deploy：service `mapstructure-tagged-pointer-map-multi`，env `mapstructure-tagged-pointer-map-multi-test`
- functional：suite `mapstructure-tagged-pointer-map-multi-regression`，service/env 同上
- AB：baseline = 原始源码（git HEAD）单独工件，metric `mapstructure_plain_struct_decode_p95_ms`，env `mapstructure-tagged-pointer-map-multi-ab`，traffic 10%
- CD：service `mapstructure-tagged-pointer-map-multi`，env `mapstructure-tagged-pointer-map-multi-release`，strategy `canary`

## 快照范围

- source: `mapstructure.go`, `decode_hooks.go`, `error.go`, `go.mod`
- test: `mapstructure_test.go`, `decode_hooks_test.go`, `mapstructure_benchmark_test.go`, `mapstructure_bugs_test.go`, `mapstructure_examples_test.go`
- review: `.`，排除 `artifacts`、`.ariadne`、`.claude`、`.codex`、`.trae`、`.dev_sim_data`、`go_test_results.log`

## 约束与策略

- 仅 dev_sim，不推上游、不访问真实发布/实验服务、不等人工批准。
- 每 5 分钟由 Agent 查询同一任务 ID；不用单次超过 20 分钟的 sleep 代替监控；不用脚本/后台循环轮询。
- 本阶段（requirement_plan）仅产出需求与计划门禁，不执行 implement/ci_test/ab_validate/cd_release。
