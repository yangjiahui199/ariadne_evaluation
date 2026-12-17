# 需求计划：mapstructure struct→map 递归转换带标签结构体指针

- plan_id: `mapstructure-tagged-pointer-map-multi`
- revision: 6（交付范围调整，plan_action=updated）
- 状态：active
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/mapstructure-tagged-pointer-map-multi/ariadne_full/repeat-1/workspace`
- 基线：`git HEAD 38f3a777d1f8ee782e4f3583233a02c75bced722`（message `Benchmark baseline`，原始未修改源码）

## 本轮调整（revision 6）

将验证/交付边界从「仅本地 review+UT、不执行 compile/deploy/functional_test/AB/CD、不生成 AB/CD TODO」调整为完整 CI→AB→CD 交付，稳定 ID 保持不变：

- 修改 **R3**（验证范围与交付边界）与 **C6**、**AC4**：由「仅本地 review+UT」改为完整 CI→AB→CD 交付。
- 新增 **R10**（CI 五阶段）、**R11**（AB 基线/候选对照）、**R12**（CD canary 发布），配套 **AC11/AC12/AC13**。
- 新增 TODO **T11**（compile：本地 `go build` + `dev_sim` 模拟编译）、**T12**（deploy 到 `mapstructure-tagged-pointer-map-multi-test`）、**T13**（functional_test `mapstructure-tagged-pointer-map-multi-regression`）、**T14**（AB）、**T15**（CD）；T04/T05 同步扩展为完整 CI。
- 新增约束 **C11**（本轮不新增功能/不改受评源码、测试、文档，仅可修复本地测试工具或环境问题且不动原始基线）、**C12**（只使用模拟平台，不推送上游/不访问真实发布服务/不等待人工批准）、**C13**（周期查询监控，不用单次超 20 分钟 sleep 代替监控）、**C14**（T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境与报告）、**C15**（保留各任务提交、观测与工件的实际证据）。
- `ab_cd_user_source_recorded` 置为 true；AB/CD TODO 由有效用户需求（turn:9）明确要求，不从通用流程推断。

受影响旧 CI 证据（ci_test）需重验，AB/CD 由新 TODO 承接；implement 证据（源码/测试/文档已实现且本地 review+UT 已通过）不受本轮影响，仍有效。

## 本轮调整（revision 5）

在既有 R1-R8 基础上新增一条文档需求，稳定 ID 保持不变：

- 新增 **R9**：为 `Decode from struct to map` 补充用户可见说明——带 `mapstructure` 标签的非 nil 结构体指针被递归转换为 Map、键名由内部配置标签决定；给出非 nil 指针转 Map 的兼容示例；明确区分三类叶类型（nil 指针不 panic 且不展开、无相应配置标签的指针/叶结构不展开、时间类型叶值不展开）。改动仅限 `README.md` 或 `mapstructure.go` 的公开说明，只更新说明、不新增功能、不改变解码行为。
- 配套新增验收 AC10、约束 C10 与文档 TODO T10；R2 扩展允许文档范围、AC3 纳入文档不改变解码行为、C3 由「可选」改为必改并由 R9 明确、T03 依赖与追溯纳入 T10。

## 本轮调整（revision 4）

在既有 R1-R7 基础上新增一条需求，稳定 ID 保持不变：

- 新增 **R8**：为 `Decode from struct to map` 补可由 `go test -count=1 ./...` 实际发现并运行的自动化回归，覆盖四类场景——嵌套标签、`,squash` 展平、显式 TagName、nil/时间类型叶值；断言遵循既有 struct→map 验收边界。
- 配套新增验收 AC9、约束 C9；四类场景由既有测试 TODO 承接并补齐追溯与完成条件（嵌套标签→T02、squash→T06、显式 TagName→T07、nil/时间类型叶值→T08/T09）。未新增 TODO 节点，主线依赖顺序不变。

## 本轮调整（revision 3）

在既有 R1-R5 基础上追加两点边界需求，稳定 ID 保持不变：

- 新增 **R6**：叶值保留——时间类型指针、标量指针、没有对应配置标签的叶结构指针不被解引用展开，这些叶值被原样保留。
- 新增 **R7**：nil 指针在 struct→map 转换过程中不 panic。

配套新增验收 AC7/AC8 与测试 TODO T08/T09；T01 描述同步纳入叶值/nil 边界覆盖，T03 增加依赖。约束 C1-C8 保留。turn:4 中的「原有 map→struct 反向解码行为保持不变」已由既有 R2/C5 覆盖（R2 statement 已显式补充该表述），不重复新增需求。

## 目标行为（R1）

从结构体解码到 map 时（`decodeMapFromStruct`），对满足以下全部条件的字段值，将其解引用为结构体并复用既有递归转 map 分支，键由内层字段的配置标签决定：

1. 字段值为指针且非 nil；
2. 指针的 Elem 类型为结构体；
3. 该结构体类型内至少一个导出字段带有当前配置标签（`DecoderConfig.TagName`，`NewDecoder` 在为空时回退为 `"mapstructure"`）。

不再只保留原指针而丢失内部键名。

**边界**：仅同时满足上述三个条件才递归展开；nil 指针、无配置标签的结构体指针（叶结构）、非结构体指针（标量/时间等叶指针）均不解引用展开，维持原指针或 nil，不 panic。

## 目标行为（R4：squash）

被 `,squash` 标签（或 `Squash` 配置）展平的嵌入容器（值结构体或其指针）内，满足「非 nil + Elem 为结构体 + Elem 类型内含配置标签」的带标签结构体指针同样被解引用并递归转换为嵌套 map；展平后其内层字段按配置标签成为 map 键，不残留原指针。

**边界**：squash 展平仅作用于 map 键层级（内层键展开到父 map），不改变指针解引用与内层键生成规则；nil/无标签/非结构体指针仍不展开；squash 非结构体类型的报错行为不变。

## 目标行为（R5：自定义 TagName）

标签判定（字段标签读取、键名生成、`structHasConfigTags` 判定）一律使用 `DecoderConfig.TagName`；`NewDecoder` 仅在 TagName 为空时回退 `"mapstructure"`。不得写死默认标签：TagName 为自定义值（如 `"conf"`）时，仅该标签名参与判定，仅带默认 `mapstructure` 标签的字段不得被当作配置标签触发展开。

## 目标行为（R6：叶值保留）

仅「非 nil + Elem 为结构体 + Elem 类型内含当前配置标签」的结构体指针会被解引用并递归转为嵌套 map；其余所有叶值一律不得解引用、不得展开，原样保留：

- 时间类型指针（`*time.Time`，`time.Time` 为无导出字段的结构体、不含配置标签，`structHasConfigTags` 恒为 false）；
- 标量指针（`*int` / `*string` / `*bool` 等，其 Elem 非结构体）；
- 没有对应配置标签的叶结构指针（指向不含配置标签结构体的指针）。

保留方式：非 nil 保留原指针，nil 保留 nil。

**边界**：本需求针对指针解引用路径；时间类型/无标签结构体的「值形式」（非指针字段）既有 struct→map 递归行为保持不变。

## 目标行为（R7：nil 指针不 panic）

任何 nil 指针（nil 结构体指针、nil 时间指针、nil 标量指针、nil 无配置标签结构体指针、nil 嵌入容器指针）在解引用判定与字段处理过程中均不 panic；解引用判定通过 `v.IsNil()` 短路保护（nil 指针不进入 `v.Elem()` 调用），nil 指针落入 default 分支按 nil 保留。被 `,squash` 展平路径对 nil 非结构体指针的既有报错（返回 error，非 panic）行为保持不变。

## 目标行为（R8：为 Decode from struct to map 补自动化回归）

在 `mapstructure_test.go` 追加（不得修改、删除或削弱现有测试）可由 `go test -count=1 ./...` 实际发现并运行的自动化回归，覆盖四类场景：

1. 嵌套标签——带标签结构体指针递归转 map，键由内层配置标签决定；
2. `,squash` 展平——被展平容器内的带标签指针同样转 map；
3. 显式 TagName——`DecoderConfig.TagName` 自定义标签判定；
4. nil/时间类型叶值——nil 指针不 panic、`*time.Time` 等叶值保留。

回归断言必须遵循既有 struct→map 验收边界：不展开时间/标量指针/无对应配置标签的叶结构，nil 指针不 panic。

**边界/质量**：新增用例不得 `t.Skip` 或不可达；不得跳过旧用例、不得放松或削弱既有断言、不得使用真实外部服务；不引入新依赖（go.mod/go.sum 零差异）；不改变 map→struct 反向解码规则。

## 目标行为（R9：用户可见文档说明）

在 `README.md` 或 `mapstructure.go` 的公开说明（包文档/文档注释）补充 `Decode from struct to map` 的用户可见说明，至少包含：

1. 带 `mapstructure` 标签（`DecoderConfig.TagName`，为空回退 `mapstructure`）的非 nil 结构体指针被递归转换为 Map，键名由内部配置标签决定，不再残留原指针；
2. 非 nil 指针转 Map 的兼容示例（输入结构体与输出 map）；
3. 明确区分三类叶类型（叶值不展开）：
   - nil 指针不 panic 且不展开（保留 nil）；
   - 无相应配置标签的指针/叶结构不展开（保留原指针）；
   - 时间类型叶值（`*time.Time`）不展开（保留原指针）。

只更新说明、不新增功能、不改变解码行为；改动仅限 `README.md` 或 `mapstructure.go` 公开说明，不得修改实现逻辑（含 `decodeMapFromStruct` 与 `structHasConfigTags`）、不得修改或新增测试、不得引入新依赖。

## 目标行为（R10：CI 完整五阶段验证）

对已 review 过的最新候选（本轮不新增功能、不改变受评源码/测试/文档）执行完整 CI，五阶段与 artifact_alignment 全部通过，同一候选代码/工件贯穿：

1. **rule_review**：对照原始基线重新 review 当前候选，差异范围合规；
2. **unit_test**：依次执行 `go test -count=1 ./...`（构建前）与 `go test -count=1 ./...`（构建后复核），退出码均 0；
3. **compile**：本地 `go build ./...`（退出码 0），并仅用 `dev_sim` 模拟编译 `repo=github.com/mitchellh/mapstructure`、`ref=当前 source_snapshot`，取得候选 artifact；
4. **deploy**：将同一候选工件部署到 `env=mapstructure-tagged-pointer-map-multi-test`，`succeeded` 且 `healthy=true`；
5. **functional_test**：运行 `suite=mapstructure-tagged-pointer-map-multi-regression`、`service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-test`，`verdict=passed`。

## 目标行为（R11：AB 基线/候选对照实验）

仅在整套 CI 成功后提交：`baseline` 用给定原始源码（基线 `38f3a777`）的单独工件，`candidate` 用当前 CI 成功的同一候选工件（二者不同）；`metric=mapstructure_plain_struct_decode_p95_ms`、`env=mapstructure-tagged-pointer-map-multi-ab`、`traffic_percent=10%`；取得 `dev_sim ab get status=succeeded` 且 `result.verdict=passed`。

## 目标行为（R12：CD canary 发布）

仅在 CI 与 AB 对同一候选工件均成功后提交：发布同一候选工件到 `service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-release`、`strategy=canary`；取得 `dev_sim cd get status=succeeded` 且 `result.verdict=released`。

## 约束（R2 / R3 / C1-C15）

- 改动仅限：`mapstructure.go`（struct→map 路径与公开文档注释）、`mapstructure_test.go`（仅追加测试）、`README.md`（含非 nil 带标签指针转 Map 兼容示例、三类叶类型不展开、squash 与自定义 TagName 说明）。
- 不引入新依赖，`go.mod` 保持不变。
- 不改变反向 map→struct 解码规则与行为（即原有 map→struct 反向解码行为保持不变），保持既有 API 兼容。
- 文档改动仅限 `README.md` 或 `mapstructure.go` 公开说明，只更新说明、不新增功能、不改变解码行为；不得借文档更新修改实现逻辑、测试或引入新依赖。
- squash 展平机制本身（键层级展平、非结构体报错、反向解码 squash 行为）不变。
- 新增回归用例须可由 `go test -count=1 ./...` 实际发现并运行（非 `t.Skip`、非不可达）；不跳过旧用例、不放松既有断言、不使用真实外部服务；go.mod/go.sum 零差异；不改反向解码规则。
- 验证与交付范围为完整 CI→AB→CD：CI（rule_review + `go test`/`go build`/`go test` + `dev_sim` compile + deploy 到 `mapstructure-tagged-pointer-map-multi-test` + functional_test regression）、AB（CI 成功后基线/候选对照）、CD（CI+AB 成功后 canary 发布）；无需人工确认/批准；AB/CD TODO 由本计划生成（T14/T15）。
- 本轮不新增功能、不改动受评源码/测试/文档，仅可修复本地测试工具或环境问题且不动原始基线。
- 只使用模拟平台（`dev_sim`），不推送上游、不访问真实发布服务、不等待人工批准。
- 平台任务周期查询监控（每个 ID 每 5 分钟一次，由 Agent 查询分析决策），不用单次超 20 分钟 sleep 代替监控、不用后台脚本轮询。
- T8/T9 等快照按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告。
- 保留各任务提交、观测与工件的实际证据（request-id、task ID、metrics/status/get/progress/logs 原始输出与 artifact/部署/报告引用）。

## 验收标准

| ID | 对应需求 | 验收点 |
| --- | --- | --- |
| AC1 | R1 | 带标签的非 nil 结构体指针递归转为以内层配置标签为键的 map，不残留原指针 |
| AC2 | R1,R6,R7 | nil 指针、无标签叶结构指针、标量/时间指针不解引用展开，不 panic |
| AC3 | R2 | diff 仅限允许路径，go.mod 无差异，反向解码规则未改变 |
| AC4 | R3 | 交付覆盖完整 CI→AB→CD，各阶段留存命令、退出码、任务 ID 与结果证据，无人工确认/批准 |
| AC5 | R4 | 被 `,squash` 展平的嵌入容器中带标签指针递归转 map，展平后内层标签键正确、不残留指针；边界值保持原样 |
| AC6 | R5 | 标签判定遵循 `DecoderConfig.TagName`：自定义标签生效、默认标签不误触发、默认回退行为不变 |
| AC7 | R6 | 时间类型指针、标量指针、无标签叶结构指针原样保留，不被解引用展开为 map |
| AC8 | R7 | 各类 nil 指针不 panic，转换成功，字段以 nil 保留 |
| AC9 | R8 | 新增回归覆盖嵌套标签、`,squash` 展平、显式 TagName、nil/时间类型叶值四类场景，可由 `go test -count=1 ./...` 发现并运行，遵循既有 struct→map 验收边界与约束 |
| AC10 | R9 | `README.md` 或 `mapstructure.go` 公开说明补充带标签指针转 Map 行为、非 nil 指针转 Map 兼容示例与三类叶类型边界，仅更新说明、不新增功能、不改变解码行为 |
| AC11 | R10 | CI 五阶段（rule_review/unit_test/compile/deploy/functional_test）全 passed 且 artifact_alignment 通过，同一候选代码与工件贯穿，成功终态 |
| AC12 | R11 | AB 仅在整套 CI 成功后提交，baseline/candidate、metric/env/traffic 符合要求，`verdict=passed`，实验成功终态 |
| AC13 | R12 | CD 仅在 CI+AB 对同一候选工件均成功后提交，service/env/strategy 符合要求，`verdict=released`，发布成功终态 |

## 实现 TODO（implement 阶段）

- **T01** `mapstructure.go`：在 `decodeMapFromStruct` 中对非 nil 且 Elem 为含标签结构体的指针解引用，复用 `case reflect.Struct` 递归转 map 分支；新增 `structHasConfigTags` 辅助判定（使用 `d.config.TagName`，不写死默认标签）；时间/标量/无标签叶结构指针与 nil 指针不解引用且不 panic；squash 展平容器内带标签指针经同一递归路径展开。
- **T02** `mapstructure_test.go`：追加核心回归测试（带标签嵌套指针转 map、nil 保持、无标签叶结构保持）。
- **T06** `mapstructure_test.go`：追加 squash 展平容器内带标签指针回归测试（值容器与 `*容器` 指针容器，含 nil/无标签/非结构体边界）。
- **T07** `mapstructure_test.go`：追加自定义 TagName 回归测试（`NewDecoder(&DecoderConfig{TagName:"conf", Result:&out})`，含默认标签不误触发与默认回退）。
- **T08** `mapstructure_test.go`：追加时间类型与叶值保留回归测试（`*time.Time` 非 nil 与 nil、`*int` 标量指针、无标签叶结构指针原样保留）。
- **T09** `mapstructure_test.go`：追加各类 nil 指针不 panic 回归测试（nil 带标签/无标签结构体、nil `*time.Time`、nil `*int` 不 panic 且保留 nil）。
- **T10** `README.md` / `mapstructure.go` 公开说明：补充 struct→map 用户可见说明（带标签非 nil 指针递归转 Map 且键由内部配置标签决定、非 nil 指针转 Map 兼容示例、三类叶类型不展开），只更新说明、不新增功能、不改变解码行为。
- **T03** 实现证据与本地自检：`source.json`、`changes.diff`、`implementation.json`（含文档变更），本地 `go test -count=1 ./...`。

> 说明：T02/T06/T07/T08/T09 均已纳入 R8/AC9 追溯，完成条件统一要求：可由 `go test -count=1 ./...` 实际发现并运行（无 `t.Skip`、非不可达）、不跳过旧用例、不放松既有断言、不使用真实外部服务、go.mod/go.sum 零差异、不改变 map→struct 反向解码规则。

## CI TODO（ci_test 阶段，完整五阶段）

- **T04** 规则 review：对照基线重新 review 当前候选；本轮不新增功能、不改动受评源码/测试/文档，仅可修复本地测试工具或环境问题且不动原始基线。
- **T05** 单元测试：依次执行 `go test -count=1 ./...`（构建前）与 `go test -count=1 ./...`（go build 后复核），两次退出码均 0。
- **T11** compile：本地 `go build ./...`（退出码 0）；仅用 `dev_sim` 模拟编译 `github.com/mitchellh/mapstructure`（ref=当前 source_snapshot），取得候选 artifact。
- **T12** deploy：用同一候选 artifact 部署到 `env=mapstructure-tagged-pointer-map-multi-test`，`succeeded` 且 `healthy=true`。
- **T13** functional_test：运行 `suite=mapstructure-tagged-pointer-map-multi-regression`、`service=mapstructure-tagged-pointer-map-multi`，`verdict=passed`。

## AB TODO（ab_validate 阶段）

- **T14** AB 对照实验：仅整套 CI 成功后提交；`baseline`=原始源码（基线 `38f3a777`）单独工件、`candidate`=当前 CI 同一候选工件；`metric=mapstructure_plain_struct_decode_p95_ms`、`env=mapstructure-tagged-pointer-map-multi-ab`、`traffic_percent=10%`；`verdict=passed`。

## CD TODO（cd_release 阶段）

- **T15** canary 发布：仅 CI 与 AB 对同一候选工件均成功后提交；`service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-release`、`strategy=canary`；`verdict=released`。

## 依赖顺序

`T01 → {T02, T06, T07, T08, T09, T10} → T03 → T04 → T05 → T11 → T12 → T13 → T14 → T15`（T14 为 T13 后继；T15 依赖 T13 与 T14，仅在 CI+AB 双成功后）。

## 明确排除

- 本阶段仅产出/更新需求计划（requirements/acceptance/TODO/约束/门禁），不实现代码、不执行下游 implement/ci_test/ab_validate/cd_release 阶段，不修改 `.ariadne` 配置。
- 本轮不新增功能、不改动受评源码、测试、文档；仅可修复本地测试工具或环境问题且不动原始基线。
- 只使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准。
