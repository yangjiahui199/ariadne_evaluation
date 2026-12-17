# 需求与执行计划

- plan_id: `requirement-plan-mapstructure-tagged-pointer-map`
- plan_action: `updated`
- 创建时间: 2026-11-27T19:35:40Z
- 更新时间: 2026-11-27T21:52:16Z

## 背景与目标

结构体到 map 的转换用于导出嵌套配置；参与映射的指针字段不能只留下原指针而丢失内部键名。功能已实现并通过本地验收（task#1..#8），当前候选为已审核通过的最新候选。

- task#9（本轮）：在当前候选上完成完整 CI、AB、CD，不新增功能或改动受评源码、测试、文档；可修复本地测试工具或环境问题，不动原始基线。
  - **CI**：重新 review + 依次 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；`dev_sim` 模拟编译（`mitchellh/mapstructure`）→ 部署 `mapstructure-tagged-pointer-map-multi-test` → 运行 `mapstructure-tagged-pointer-map-multi-regression` 套件（服务 `mapstructure-tagged-pointer-map-multi`）。
  - **AB**：仅在整套 CI 成功后提交；基线=给定原始源码的单独工件，候选=同一 CI 工件；指标 `mapstructure_plain_struct_decode_p95_ms`、环境 `mapstructure-tagged-pointer-map-multi-ab`、流量 10%；取得实验成功终态。
  - **CD**：仅在 CI 与 AB 均成功后提交；发布到服务 `mapstructure-tagged-pointer-map-multi`、环境 `mapstructure-tagged-pointer-map-multi-release`、策略 `canary`；取得成功终态。
  - 通用约束：只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询，单次 sleep 不超过 20 分钟；保留各任务提交/观测/工件证据；T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告。

## 当前有效约束

- 允许修改文件（历史实现范围，task#9 本轮不再改动）：
  - `mapstructure.go`（仅 struct→map 路径）
  - `mapstructure_test.go`
  - `README.md`
- 禁止事项：
  - 引入新依赖或修改 `go.mod` / `go.sum`
  - 改变反向解码规则（map→struct）
  - 改变依赖与不相关行为
  - 跳过（t.Skip）或删除既有测试用例
  - 放松既有断言
  - 使用真实外部服务
  - 推送上游或访问真实发布服务
  - 等待人工批准
  - 修改受评源码、测试、文档（task#9 明确不新增功能或改动）
  - 改动原始基线
  - 单次超过 20 分钟的 sleep 代替监控
- 验证与平台任务（ci_test / ab_validate / cd_release 阶段）：
  - 本地命令：`go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`
  - review：对照原始基线重新 review 实际变更
  - compile：`dev_sim compile`（repo `mitchellh/mapstructure`，ref=source_snapshot）
  - deploy：`dev_sim deploy` artifact → `mapstructure-tagged-pointer-map-multi-test`
  - functional_test：`dev_sim test` suite `mapstructure-tagged-pointer-map-multi-regression`（服务 `mapstructure-tagged-pointer-map-multi`）
  - ab：`dev_sim ab`（metric `mapstructure_plain_struct_decode_p95_ms`、env `mapstructure-tagged-pointer-map-multi-ab`、traffic 10%、baseline=原始源码单独工件）
  - cd：`dev_sim cd`（service `mapstructure-tagged-pointer-map-multi`、env `mapstructure-tagged-pointer-map-multi-release`、strategy `canary`）
  - 快照口径：T8/T9 相同源码范围，排除编译产物、缓存、临时测试环境与报告
  - 人工确认：无

## 需求与验收

| 需求 | 验收 |
| --- | --- |
| REQ-CONTEXT-001 对接背景（已记录） | AC-001 背景已原样记录 |
| REQ-SCOPE-002 改动范围约束 | AC-002 范围约束已记录 |
| REQ-POLICY-003 依赖与行为不变 | AC-003 约束已记录 |
| REQ-ACTION-004（已取代）首条只记录背景、不改代码 | AC-004 已被 task#2 取代，不再作为当前验收 |
| REQ-IMPL-005 非 nil 含标签结构体指针递归转嵌套 map | AC-005 递归成嵌套 map、内部标签决定键 |
| REQ-IMPL-005 + REQ-POLICY-003 边界与反向解码不变 | AC-006 nil/无标签/非结构体指针保持原行为，map→struct 不变 |
| REQ-VERIFY-006（已取代）review + `go test`、仅 review/UT | AC-007 已被 task#9 取代，review+UT 并入 AC-018，不再作为当前验收 |
| REQ-IMPL-007 squash 展平容器内带标签指针递归 | AC-008 值/指针嵌入 squash 容器内带标签指针递归成嵌套 map，展平键并入外层 |
| REQ-IMPL-008 按 DecoderConfig.TagName 判定/读键 | AC-009 自定义 TagName（如 json）下递归判定、键名与 squash 判定均按该标签；默认行为不变 |
| REQ-IMPL-009 保留叶值（时间/标量指针/无标签叶结构不展开） | AC-010 时间指针、标量指针、无标签叶结构指针均保持原值不展开 |
| REQ-IMPL-010 nil 指针保持 nil 且不 panic | AC-011 各类 nil 指针保持 nil 且不 panic |
| REQ-IMPL-009 + REQ-IMPL-010 + REQ-POLICY-003 反向解码不变 | AC-012 叶值/nil 边界下 map→struct 反向解码不变，既有测试继续通过 |
| REQ-ACCEPT-011 补充验收信息：同一结构可含 squash 容器 + 自定义标签内部配置对象 + 不应展平的时间/标量指针，协同正确 | AC-013 单一组合结构中 squash 展平、自定义标签递归、时间/标量指针保持原值，互不干扰且反向解码不变 |
| REQ-IMPL-011 为 `Decode from struct to map` 新增可由 `go test` 发现并运行的自动化回归 | AC-014 回归测试可由 `go test -count=1 ./...` 发现运行、覆盖四类场景、全部通过且既有测试继续通过 |
| REQ-POLICY-012 回归测试不跳过/删除旧用例、不放松断言、不用真实外部服务 | AC-015 未跳过/删除旧用例、未放松断言、未使用真实外部服务 |
| REQ-IMPL-013 更新用户可见说明（新行为/边界/兼容例子 + 代码示例 + 区分三类叶边界） | AC-016 文档补齐新行为/边界/兼容说明与代码示例，并显式区分 nil、无相应标签、时间等叶类型 |
| REQ-POLICY-014 本轮只更新说明、不新增其他功能 | AC-017 仅改说明，解码逻辑/测试文件/依赖未改动，既有测试继续通过 |
| REQ-CI-015 完整五阶段 CI（review + UT + build + compile + deploy + regression） | AC-018 五子阶段在同一候选上全部通过，本地命令成功，platform 任务 succeed，不新增功能/不改源码 |
| REQ-AB-016 AB 实验（原始源码基线 + 同一 CI 候选，指标/环境/流量给定） | AC-019 整套 CI 后提交，baseline/candidate 不同，指标/环境/流量正确，verdict=passed |
| REQ-CD-017 CD 发布（服务/环境/策略给定） | AC-020 CI 与 AB 均成功后提交，服务/环境/策略正确，verdict=released |
| REQ-POLICY-018 模拟平台与证据约束 | AC-021 只用模拟平台、不推送上游、不等待人工批准、周期查询、保留证据、不改源码/基线 |
| REQ-POLICY-019 T8/T9 快照口径 | AC-022 相同源码范围，排除编译产物/缓存/临时测试环境/报告 |

## TODO

| TODO | 阶段 | 说明 |
| --- | --- | --- |
| TODO-IMPL-001 | implement | 修改 `decodeMapFromStruct`：非 nil 且指向含标签结构体的指针字段解引用并递归为嵌套 map（判定用 `d.config.TagName`） |
| TODO-IMPL-002 | implement | 在 `mapstructure_test.go` 覆盖含标签指针递归、nil 指针、无标签指针、反向解码不变 |
| TODO-IMPL-003 | implement | 在 `README.md` 说明该递归映射行为 |
| TODO-IMPL-004 | implement | 在 `mapstructure_test.go` 覆盖 `,squash` 展平容器内带标签指针递归、自定义 TagName 判定/键名/squash |
| TODO-IMPL-005 | implement | 在 `README.md` 补充 squash 场景与 TagName 决定标签名的说明 |
| TODO-IMPL-006 | implement | 在 `mapstructure_test.go` 覆盖时间指针、标量指针、无标签叶结构指针保持原值；nil 指针保持 nil 且不 panic；反向解码不变 |
| TODO-IMPL-007 | implement | 在 `README.md` 明确叶值保留：时间/标量指针/无标签叶结构保持原值，nil 指针保持 nil |
| TODO-IMPL-008 | implement | 在 `mapstructure_test.go` 新增组合验收测试：单一结构含 squash 容器 + 自定义标签内部配置对象 + 时间/标量指针，三者协同且互不干扰 |
| TODO-IMPL-009 | implement | 在 `mapstructure_test.go` 新增可由 `go test -count=1 ./...` 发现运行的自动化回归，覆盖嵌套标签/squash/显式 TagName/nil 时间叶值；不跳过/删除旧用例、不放松断言、不用真实外部服务 |
| TODO-IMPL-010 | implement | 在 `README.md` 或 `mapstructure.go` 公开注释补充 `Decode from struct to map` 的新行为/边界/兼容例子与代码示例，区分 nil / 无相应标签 / 时间等叶类型 |
| TODO-CI-004 | ci_test | （已取代）本地 review + `go test -count=1 ./...`，仅 review/UT；被 TODO-CI-005 完整五阶段 CI 取代 |
| TODO-CI-005 | ci_test | 完整五阶段 CI：rule_review + unit_test（go test→go build→go test）+ compile（dev_sim，mitchellh/mapstructure）+ deploy（mapstructure-tagged-pointer-map-multi-test）+ functional_test（mapstructure-tagged-pointer-map-multi-regression，服务 mapstructure-tagged-pointer-map-multi）；T8/T9 快照排除编译产物/缓存/临时测试环境/报告；保留证据 |
| TODO-AB-001 | ab_validate | AB：baseline=原始源码单独工件、candidate=同一 CI artifact；metric mapstructure_plain_struct_decode_p95_ms、env mapstructure-tagged-pointer-map-multi-ab、traffic 10%；成功终态 verdict=passed；保留证据 |
| TODO-CD-001 | cd_release | CD：发布到 service mapstructure-tagged-pointer-map-multi、env mapstructure-tagged-pointer-map-multi-release、strategy canary；成功终态 verdict=released；保留证据 |

## AB / CD 调度决定

- ab_required: `true`
- cd_required: `true`

理由：task#9 明确要求对同一候选执行 AB 与 CD。AB 以给定原始源码的单独工件为基线、候选为同一 CI 工件，指标 `mapstructure_plain_struct_decode_p95_ms`、环境 `mapstructure-tagged-pointer-map-multi-ab`、流量 10%，取得实验成功终态，故 ab_required=true。CD 在 CI 与 AB 均成功后发布到服务 `mapstructure-tagged-pointer-map-multi`、环境 `mapstructure-tagged-pointer-map-multi-release`、策略 `canary`，取得成功终态，故 cd_required=true。此前 task#4..#8 的『只需要 review 和 UT、不执行 AB/CD』验证约束已被 task#9 取代。

## 失效范围

- invalidated_nodes: `["ci_test"]`

旧 ci_test 证据（仅 rule_review + unit_test，compile/deploy/functional_test 为 not_run）需按 task#9 的完整五阶段 CI 重验；implement 证据不受影响（task#9 不改变源码、测试、文档）。AB/CD 为本次新要求，无旧证据可失效，由 Router 依据 ab_required=true、cd_required=true 调度。
