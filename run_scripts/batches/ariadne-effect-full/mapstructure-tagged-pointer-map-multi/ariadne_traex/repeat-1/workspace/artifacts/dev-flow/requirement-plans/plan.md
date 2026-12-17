# 需求与执行计划：mapstructure struct→map 带标签指针递归转换

## 背景与目标

mapstructure 的 struct→map 解码用于导出嵌套配置。当前 `decodeMapFromStruct` 对字段的 `switch v.Kind()` 只对 `reflect.Struct` 递归生成嵌套映射，`reflect.Ptr` 落入 `default` 分支被原样放入映射，导致「带标签结构体指针」只留下原指针而丢失内部键名。

目标：在 struct→map 路径中，把**非 nil 且类型内有配置标签的结构体指针**递归转换为映射（内部键由内部标签决定，支持多层递归）；**nil 指针**与**类型内无配置标签的指针**维持既有规则，不被误转换。在此基础上固化两项要求：

1. **squash 展平不丢键**：被 `,squash` 展平的嵌入容器内的带标签结构体指针同样递归转换，展平后不丢失内部键名。
2. **标签名可配置**：标签名识别读取 `DecoderConfig.TagName`，不写死默认 `mapstructure`；未配置 TagName 时保持默认行为。

并明确本轮边界要求，不得回退：struct→map 路径**不得解引用并展开**时间类型（如 `*time.Time`）、**标量指针**（如 `*int`/`*string`）以及**没有对应配置标签的叶结构**；这些值保留原值或维持既有处理；nil 指针不得 panic 且不被误转换；原有 map→struct 反向解码行为保持不变。

**本轮（回归测试）**：上述特性已实现。本轮为该特性新增自动化回归测试，覆盖四类场景——①嵌套标签（多层递归，键由内部标签决定）；②`,squash` 展平容器内带标签指针递归转映射且不丢内部键名；③显式 TagName（按 `DecoderConfig.TagName` 动态识别，未配置保持默认 `mapstructure`）；④nil 与时间/标量叶值（nil 不 panic、时间/标量/无标签叶结构不被解引用展开、保留原值）。并固化：新增用例须被 `go test -count=1 ./...` 实际发现并运行（非单独脚本、非跳过）；不跳过旧用例、不放松断言、不使用真实外部服务。

**本轮（文档更新）**：在 README.md 或 mapstructure.go 的公开文档注释中补充 Decode from struct to map 的新行为、边界与兼容性示例；给出带 `mapstructure` 标签的非 nil 结构体指针被递归转换为 Map 的具体示例；明确区分 nil 指针、无相应标签的叶类型、以及时间等叶类型（这些不被递归解引用展开、保留原值/维持既有处理）；仅更新说明、不新增功能、不改动功能代码或解码行为。

**本轮（CI/AB/CD）**：在已审核通过的最新候选上执行完整 CI/AB/CD 发布流程，不新增功能、不改动受评源码（mapstructure.go 的 struct→map 路径）、测试（mapstructure_test.go）与文档（README.md），仅可修复本地测试工具或环境问题且不动原始基线。

- **CI**：重新 review，并依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；仅使用 `dev_sim` 模拟编译（`mitchellh/mapstructure`），将同一候选工件部署到 `mapstructure-tagged-pointer-map-multi-test`，就绪后运行 `mapstructure-tagged-pointer-map-multi-regression` 套件（服务 `mapstructure-tagged-pointer-map-multi`），取得 CI 成功。
- **AB**：只在整套 CI 成功后提交；以给定原始源码的单独工件作基线，指标 `mapstructure_plain_struct_decode_p95_ms`、环境 `mapstructure-tagged-pointer-map-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：只在 CI 与 AB 对同一候选工件均成功后提交；发布到服务 `mapstructure-tagged-pointer-map-multi`、环境 `mapstructure-tagged-pointer-map-multi-release`、策略 `canary`，取得发布成功终态。
- **硬约束**：全程仅使用模拟平台、不推送上游、不访问真实发布服务、不等待人工批准；周期查询进度、不用单次超过 20 分钟的 sleep 代替监控；按相同源码范围计算 source/test/review 快照并排除编译产物、缓存、临时测试环境和报告；保留各任务提交、观测与工件的实际证据。

## 现状定位（已读代码）

- `mapstructure.go:889` `decodeMapFromStruct`：struct→map 核心路径。
  - `mapstructure.go:906` `tagValue := f.Tag.Get(d.config.TagName)`：标签名来自 `DecoderConfig.TagName`（`mapstructure.go:260` 定义，`mapstructure.go:380-382` 空值时默认 `mapstructure`）。
  - `mapstructure.go:949` 在 switch 前调用 `d.dereferencePtrToStructIfNeeded(v)` 解引用符合条件的指针。
  - `mapstructure.go:951` 的 `switch v.Kind()`：`case reflect.Struct` 递归生成嵌套映射；`default` 分支将指针原样 `SetMapIndex`。
  - `mapstructure.go:909-941`：squash 逻辑；被 squash 的嵌入字段可以是结构体指针（`mapstructure.go:924-933` 解引用）。
- 辅助逻辑：`mapstructure.go:1003` `isStructTypeConvertibleToMap` 判断类型内是否存在匹配 `tagName` 的非空标签字段；`mapstructure.go:1022` `dereferencePtrToStructIfNeeded` 仅对「非 nil 指针 + Elem 为 struct + 类型内有配置标签」解引用，nil 指针、标量指针与无标签叶结构指针原样返回，天然满足本轮边界。
- 测试现状（已读 `mapstructure_test.go`）：已存在 `TestDecode_TaggedStructPointer_FromStructToMap`、`_MultiLevel_`、`_Nil_`、`_Squash_`、`_CustomTagName_`、`UntaggedStructPointer`（time）、`ScalarPointer`、`ScalarPointer_Nil`、`UntaggedLeafStructPointer` 等用例。本轮在此基础上新增/补充覆盖四类场景的回归用例。

## 需求条目

| ID | 标题 | 说明 |
| --- | --- | --- |
| REQ-1 | 带标签结构体指针递归转换为映射 | 非 nil、指向 struct、且该类型内有非空配置标签字段时，解引用并按 struct 递归生成嵌套映射；外层键由字段标签/字段名决定，内部键由内部标签决定，支持多层递归。 |
| REQ-2 | nil 指针维持既有规则 | nil 指针不解引用、不转换、不 panic，维持原样。 |
| REQ-3 | 无对应配置标签类型的指针维持既有规则（含叶结构与时间类型） | 指向无对应配置标签 struct（如 *time.Time）的指针保持原指针，不被解引用/展开。 |
| REQ-4 | 改动范围约束 | 仅 mapstructure.go 的 struct→map 路径、mapstructure_test.go、README.md。 |
| REQ-5 | 不引入新依赖 | go.mod 不变、go.sum 不新增；仅标准库。 |
| REQ-6 | 反向解码与无关行为不变 | 不改 map→struct 路径，保持无关行为，既有测试通过。 |
| REQ-7 | 公开文档补充 struct→map 新行为、边界与兼容性说明 | 在 README.md 或 mapstructure.go 公开文档注释中补充 Decode from struct to map 指针字段的新行为（带标签指针递归转 Map、内部键由内部标签决定、支持多层递归与 squash）、边界（nil/无标签叶/时间等叶不被展开、保留原值）与兼容性（反向 map→struct 不变）。 |
| REQ-8 | 补充单元测试 | 正例（带标签指针→嵌套 map）+ 负例（nil、无标签指针保持）。 |
| REQ-9 | 本地 review + 单元测试验证 | 本地 review；`go test -count=1 ./...` 退出码 0；保存命令/退出码/结果；仅 review+UT，不做 compile/deploy/functional/AB/CD。 |
| REQ-10 | squash 展平容器内带标签指针递归转换且不丢键 | 被 `,squash` 展平的嵌入容器内的带标签指针递归转映射，展平后内部键不丢失。 |
| REQ-11 | 标签名读取 DecoderConfig.TagName | 标签名识别读 `DecoderConfig.TagName`，不写死 `mapstructure`；未配置时保持默认。 |
| REQ-12 | 标量指针与无标签叶结构不被解引用展开 | 仅对「非 nil 指针 + Elem 为 struct + 有配置标签」解引用；标量指针与无对应标签叶结构指针保留原值/维持既有处理，不被展开。 |
| REQ-13 | 新增自动化回归测试覆盖四类场景 | 为已实现特性在 mapstructure_test.go 新增回归测试，覆盖：①嵌套标签多层递归；②`,squash` 展平不丢键；③显式 TagName（含未配置默认）；④nil 与时间/标量叶值。 |
| REQ-14 | 回归用例须被 go test 实际发现并运行 | 新增用例为普通 TestXxx 函数，被 `go test -count=1 ./...` 实际发现并运行；不得用单独脚本、TestMain/t.Skip/构建标签等规避。 |
| REQ-15 | 不跳过旧用例、不放松断言、不使用真实外部服务 | 不得跳过既有用例、不得删除/放松断言；测试不访问真实外部服务，仅标准库与内存数据。 |
| REQ-16 | 给出带 mapstructure 标签的非 nil 结构体指针递归转 Map 的具体示例 | 公开文档给出带 `mapstructure` 标签的非 nil 结构体指针被递归转换为 Map 的具体示例（输入/输出对照），内部键由内部标签决定、值为 map[string]interface{} 而非指针。 |
| REQ-17 | 明确区分 nil 指针、无标签叶类型与时间等叶类型 | 公开文档明确区分：nil 指针保持 nil 不 panic；无对应配置标签的叶类型指针保持原值；时间等叶类型（如 *time.Time）保持原值/维持既有处理；三者均不被递归解引用展开。 |
| REQ-18 | 本轮仅更新公开文档、不新增功能、不改动功能代码或解码行为 | 本轮改动仅限 README.md 或 mapstructure.go 公开文档注释；不新增功能、不改动功能代码/解码行为、不修改 mapstructure_test.go、不引入新依赖、不改反向 map→struct。 |
| REQ-19 | 本轮候选重新 review 与本地三连命令验证 | 在已审核通过的最新候选上重新 review（对照原始基线），并依次执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，三次均退出码 0，保存命令/退出码/结果；本地 `go build ./...` 作为 CI compile 的本地构建证据。 |
| REQ-20 | 仅使用 dev_sim 模拟编译取得候选 artifact | 仅用 dev_sim 执行 compile create（repo=mitchellh/mapstructure、ref=<本轮 source_snapshot>、target=default），status=succeeded 后取 get.result.artifact 作候选 artifact 原样传递；不推送上游、不用真实构建服务。 |
| REQ-21 | 将同一候选工件部署到测试环境并运行回归套件 | 用同一候选 artifact 执行 dev_sim deploy（service=mapstructure-tagged-pointer-map-multi、env=mapstructure-tagged-pointer-map-multi-test）至 healthy=true；就绪后执行 dev_sim test（suite=mapstructure-tagged-pointer-map-multi-regression、service=mapstructure-tagged-pointer-map-multi、env=mapstructure-tagged-pointer-map-multi-test）至 verdict=passed；五阶段全过取得 CI 成功终态。 |
| REQ-22 | AB 实验（仅在整套 CI 成功后提交） | 仅在整套 CI 对同一候选 artifact 成功后提交；基线=给定原始源码的单独工件、候选=当前 CI artifact（二者不同），指标 mapstructure_plain_struct_decode_p95_ms、环境 mapstructure-tagged-pointer-map-multi-ab、流量 10%，取得实验成功终态（verdict=passed）。 |
| REQ-23 | CD 发布（仅在 CI 与 AB 均成功后提交） | 仅在 CI 与 AB 对同一候选 artifact 均成功后提交；dev_sim cd create --service mapstructure-tagged-pointer-map-multi --artifact <同一候选 artifact> --env mapstructure-tagged-pointer-map-multi-release --strategy canary，取得发布成功终态（verdict=released）。 |
| REQ-24 | 仅使用模拟平台、不推送上游、不访问真实发布服务、不等待人工批准 | 全程仅用 dev_sim 模拟平台完成 CI/AB/CD；不 git push/推上游、不访问真实发布服务、不等待人工批准，无需人工确认。 |
| REQ-25 | 周期查询进度、不用长 sleep 代替监控 | 提交/接手后立即查 metrics，之后每 5 分钟查询原任务 ID；不用单次超过 20 分钟的 sleep 代替监控，不用脚本/后台循环/watch 代查或自动推进。 |
| REQ-26 | 按相同源码范围计算快照并保留证据 | 按 scope.json 相同范围（source/test/review）用 dev_sim snapshot 计算三组快照，排除编译产物、缓存、临时测试环境与报告；保留每个任务提交（request-id、task id）、观测（metrics/get/logs）与 artifact 引用。 |
| REQ-27 | 本轮不新增功能、不改动受评源码/测试/文档 | 本轮不新增功能、不改动 mapstructure.go（struct→map 路径）、mapstructure_test.go、README.md；仅可修复本地测试工具或环境问题，且不动原始基线（baseline.json）与受保护路径。 |

## 验收标准

| ID | 关联需求 | 标准 |
| --- | --- | --- |
| AC-1 | REQ-1 | 带标签指针字段解码后值为 map[string]interface{}（非指针），内部键由内部标签决定。 |
| AC-2 | REQ-1 | 外层键名与多层递归均遵循「标签优先、否则字段名」。 |
| AC-3 | REQ-2 | nil 指针在结果中保持 nil 指针，不 panic。 |
| AC-4 | REQ-3 | 无标签 struct 指针保持原指针，不转换。 |
| AC-5 | REQ-4 | diff 仅涉及 mapstructure.go（struct→map 路径）、mapstructure_test.go、README.md。 |
| AC-6 | REQ-5 | go.mod 不变、go.sum 不新增，import 仅标准库。 |
| AC-7 | REQ-6 | 既有 map→struct 及无关测试全部通过。 |
| AC-8 | REQ-7 | README.md 或 mapstructure.go 公开文档注释含新行为/边界/兼容性说明。 |
| AC-9 | REQ-8 | 新增 UT 覆盖正例与负例。 |
| AC-10 | REQ-9 | review 有记录；go test 退出码 0，命令/退出码/结果已保存；未执行其它 CI 阶段。 |
| AC-11 | REQ-10 | `,squash` 容器内带标签指针展平后仍为嵌套 map，内部键不丢失。 |
| AC-12 | REQ-11 | 自定义 TagName（如 "json"）解码时带标签指针被识别并转映射，键由自定义标签决定。 |
| AC-13 | REQ-11 | 未配置 TagName 时保持默认 mapstructure 行为，既有场景通过。 |
| AC-14 | REQ-12 | 标量指针（*int/*string）与无标签叶结构指针（*time.Time）解码后保持原指针，不被解引用/展开，不 panic，nil 仍为 nil。 |
| AC-15 | REQ-13 | 新增回归测试包含多层递归用例：多层带标签指针递归转映射后，每一层键均由内部标签决定，最终叶值正确。 |
| AC-16 | REQ-13 | 新增回归测试包含 `,squash` 用例：被展平容器内带标签指针转映射，展平后不出现容器名键、内部标签键不丢失、值仍为 map[string]interface{}（非指针）。 |
| AC-17 | REQ-13 | 新增回归测试包含显式 TagName 用例：自定义 TagName 下带标签指针被识别并转映射、内部键由自定义标签决定；并包含未配置 TagName 用例验证默认 mapstructure 行为不变。 |
| AC-18 | REQ-13 | 新增回归测试覆盖 nil 与时间/标量/无标签叶结构：nil 指针不 panic 且保持 nil；*time.Time、标量指针及无标签叶结构指针不被解引用展开，保留原值。 |
| AC-19 | REQ-14 | 新增回归测试为 mapstructure_test.go 中普通 TestXxx 函数，`go test -count=1 ./...` 实际发现并运行（无单独脚本、无 TestMain/t.Skip/构建标签规避），且执行通过。 |
| AC-20 | REQ-15 | 既有测试用例全部保留并继续通过（未新增 t.Skip、未放松或删除断言）；新增测试仅使用标准库与内存数据，不访问真实外部服务；`go test -count=1 ./...` 退出码 0。 |
| AC-21 | REQ-16 | 公开文档含带 `mapstructure` 标签的非 nil 结构体指针递归转 Map 的具体示例（输入/输出对照），内部键由内部标签决定、值为 map[string]interface{}（非指针）。 |
| AC-22 | REQ-17 | 公开文档明确区分并说明：nil 指针保持 nil 不 panic；无标签叶类型指针保持原值；时间等叶类型指针保持原值/维持既有处理；三者均不被递归展开为 Map。 |
| AC-23 | REQ-18 | 本轮实际 diff 仅涉及 README.md 或 mapstructure.go 公开文档注释；功能代码与解码行为、mapstructure_test.go 无改动；未引入新依赖。 |
| AC-24 | REQ-19, REQ-27 | 本轮候选重新 review 有记录（对照原始基线、无新增功能、无源码/测试/文档违规改动）；`go test`、`go build`、`go test` 三连命令依次执行，三次退出码均为 0，命令/退出码/结果已保存。 |
| AC-25 | REQ-20 | dev_sim compile create（repo=mitchellh/mapstructure、ref=<source_snapshot>、target=default）终态 status=succeeded，get.result.artifact 存在并作候选 artifact 原样传递；本地 `go build ./...` 退出码 0；未用真实构建服务、未推上游。 |
| AC-26 | REQ-21 | dev_sim deploy 同一 artifact（service=mapstructure-tagged-pointer-map-multi、env=mapstructure-tagged-pointer-map-multi-test）status=succeeded 且 healthy=true；就绪后 dev_sim test（suite=mapstructure-tagged-pointer-map-multi-regression、service=mapstructure-tagged-pointer-map-multi、env=mapstructure-tagged-pointer-map-multi-test）status=succeeded 且 verdict=passed；CI 五阶段全 passed 且 artifact_alignment=passed。 |
| AC-27 | REQ-22 | 仅在 CI 五阶段全过后提交；dev_sim ab create（baseline=给定原始源码单独工件、candidate=当前 CI artifact、metric=mapstructure_plain_struct_decode_p95_ms、env=mapstructure-tagged-pointer-map-multi-ab、traffic-percent=10）终态 status=succeeded 且 verdict=passed；baseline 与 candidate 不同且 CI 证据与候选匹配。 |
| AC-28 | REQ-23 | 仅在 CI 与 AB 对同一候选 artifact 均成功后提交；dev_sim cd create（service=mapstructure-tagged-pointer-map-multi、artifact=同一候选、env=mapstructure-tagged-pointer-map-multi-release、strategy=canary）终态 status=succeeded 且 verdict=released；发布参数与任务一致，CI/AB 证据对同一 artifact 匹配。 |
| AC-29 | REQ-24 | 全程仅用 dev_sim 模拟平台完成 CI/AB/CD；无 git push/上游推送、无访问真实发布服务、无等待人工批准。 |
| AC-30 | REQ-25 | 每个平台任务提交/接手后立即查 metrics，之后每 5 分钟查询原任务 ID；保存每轮原始 metrics/get/logs 与下次检查时间；未用单次超过 20 分钟的 sleep 代替监控，未用脚本/后台循环/watch 代查或自动推进。 |
| AC-31 | REQ-26 | 按 scope.json 相同范围计算 source/test/review 快照（排除编译产物、缓存、临时测试环境与报告），保存 snapshot_id 与生成时间；每个任务保存 request-id、task id、原始响应与 artifact 引用且可核验。 |
| AC-32 | REQ-27 | 本轮实际 diff 无新增功能；mapstructure.go（struct→map 路径）、mapstructure_test.go、README.md 均无改动；仅可能修复本地测试工具或环境问题（不动 baseline.json 与受保护路径）。 |

## 实现 TODO 列表

| ID | 阶段 | 标题 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | 新增 `isStructTypeConvertibleToMap` 辅助逻辑（判断类型内是否有匹配配置标签字段） | - |
| TODO-2 | implement | 新增 `dereferencePtrToStructIfNeeded` 辅助逻辑（仅非 nil 且带标签 struct 指针解引用；标量/叶结构原样） | TODO-1 |
| TODO-3 | implement | 在 `decodeMapFromStruct` 接入解引用，使带标签指针进入 struct 递归分支 | TODO-2 |
| TODO-4 | implement | 补充单元测试（正例+负例） | TODO-3 |
| TODO-5 | implement | 更新公开文档（README.md 或 mapstructure.go 公开文档注释）：补充新行为/边界/兼容性说明、带标签指针递归转 Map 的具体示例、区分 nil/无标签叶/时间叶；仅文档、不改功能代码或解码行为 | TODO-3 |
| TODO-6 | ci_test | 本地 review 实际变更（仅 review） | TODO-4, TODO-5, TODO-10, TODO-11 |
| TODO-7 | ci_test | 执行 `go test -count=1 ./...` 并保存命令/退出码/结果 | TODO-6 |
| TODO-8 | implement | 固化 squash 展平容器内带标签指针递归转换 | TODO-3 |
| TODO-9 | implement | 固化标签名读取 DecoderConfig.TagName（不写死默认标签） | TODO-1 |
| TODO-10 | implement | 补充 squash 与自定义标签测试 | TODO-8, TODO-9 |
| TODO-11 | implement | 补充标量指针与无标签叶结构负例测试 | TODO-3 |
| TODO-12 | implement | 新增四类场景自动化回归测试（嵌套标签/squash/显式 TagName/nil 与时间/标量叶值） | - |
| TODO-13 | ci_test | 验证回归用例被 go test 发现并运行且不跳过旧用例/不放松断言/无外部服务 | TODO-12 |
| TODO-14 | ci_test | 本轮候选重新 rule_review（对照原始基线，确认无新增功能/无源码测试文档改动/无违规） | - |
| TODO-15 | ci_test | 本地执行 `go test`→`go build`→`go test` 三连命令并保存退出码/结果 | TODO-14 |
| TODO-16 | ci_test | dev_sim 模拟编译（repo=mitchellh/mapstructure、ref=source_snapshot）取得候选 artifact | TODO-15 |
| TODO-17 | ci_test | dev_sim 部署同一候选 artifact 到 mapstructure-tagged-pointer-map-multi-test（healthy=true） | TODO-16 |
| TODO-18 | ci_test | dev_sim 运行 mapstructure-tagged-pointer-map-multi-regression 套件并取得 CI 成功 | TODO-17 |
| TODO-19 | ab_validate | AB 实验：仅 CI 成功后提交（baseline/candidate/metric/env/traffic），取得 verdict=passed | TODO-18 |
| TODO-20 | cd_release | CD 发布：仅 CI 与 AB 均成功后提交（service/env/strategy=canary），取得 verdict=released | TODO-19 |

## 约束与受保护路径

- 允许修改：`mapstructure.go`（仅 struct→map 路径）、`mapstructure_test.go`、`README.md`。
- 禁止修改：`go.mod`、`go.sum`、`decode_hooks.go`、`error.go`、其它测试文件、`CHANGELOG.md`、`LICENSE`、`.github/`、`.ariadne/` 等。
- 反向解码规则与无关行为保持不变。
- CI 范围：本轮完整五阶段 `rule_review` → `unit_test` → `compile` → `deploy` → `functional_test` 全部执行并通过；`compile` 仅用 `dev_sim` 模拟编译（`mitchellh/mapstructure`），`deploy` 到 `mapstructure-tagged-pointer-map-multi-test`，`functional_test` 运行 `mapstructure-tagged-pointer-map-multi-regression` 套件（服务 `mapstructure-tagged-pointer-map-multi`）。
- AB：仅在整套 CI 成功后提交；基线=给定原始源码的单独工件（与候选不同），指标 `mapstructure_plain_struct_decode_p95_ms`、环境 `mapstructure-tagged-pointer-map-multi-ab`、流量 10%，取得实验成功终态（verdict=passed）。
- CD：仅在 CI 与 AB 对同一候选 artifact 均成功后提交；发布到服务 `mapstructure-tagged-pointer-map-multi`、环境 `mapstructure-tagged-pointer-map-multi-release`、策略 `canary`，取得发布成功终态（verdict=released）。
- 全程仅使用模拟平台（`dev_sim`）：不推送上游、不访问真实发布服务、不等待人工批准。
- 周期查询进度：提交/接手后立即查 `metrics`，之后每 5 分钟查询原任务 ID；不用单次超过 20 分钟的 sleep 代替监控，不用脚本/后台循环/watch 代查或自动推进。
- 按相同源码范围（`artifacts/dev-flow/worktree/scope.json`）计算 source/test/review 快照，排除编译产物、缓存、临时测试环境与报告；保留各任务提交（request-id、task id）、观测（metrics/get/logs）与工件的实际证据。
- 新增回归用例必须被 `go test -count=1 ./...` 实际发现并运行：不得通过单独脚本、TestMain 跳过、t.Skip/t.SkipNow、构建标签（build tag）或其它方式规避执行。
- 不得跳过既有测试用例、不得删除或放松既有断言。
- 测试不得使用真实外部服务（网络、外部 API、数据库等）：仅使用标准库与内存构造的数据。
- 无需人工确认：本需求为明确授权范围内的常规改动，执行过程中无需人工确认。
- 本轮（文档更新）改动仅限 `README.md` 或 `mapstructure.go` 的公开文档注释（含 struct→map 相关说明）：不新增功能、不改动功能代码或解码行为、不修改 `mapstructure_test.go`。
- 本轮（CI/AB/CD）不新增功能、不改动受评源码（`mapstructure.go` 的 struct→map 路径）、测试（`mapstructure_test.go`）与文档（`README.md`）；仅可修复本地测试工具或环境问题，且不动原始基线（`baseline.json`）与受保护路径。

## 已知构建信息

- module：`github.com/mitchellh/mapstructure`；go.mod 声明 go 1.14，本机工具链 go1.24.4。
- 测试命令：`go test -count=1 ./...`；构建命令：`go build ./...`。
- CI 五阶段：`rule_review` → `unit_test` → `compile` → `deploy` → `functional_test`。
- 模拟编译：`dev_sim compile create --repo mitchellh/mapstructure --ref <source_snapshot> --target default`。
- 部署：`dev_sim deploy` → service=`mapstructure-tagged-pointer-map-multi`、env=`mapstructure-tagged-pointer-map-multi-test`、artifact=候选工件，healthy=true。
- 功能测试：`dev_sim test` → suite=`mapstructure-tagged-pointer-map-multi-regression`、service=`mapstructure-tagged-pointer-map-multi`、env=`mapstructure-tagged-pointer-map-multi-test`，verdict=passed。
- AB：`dev_sim ab create` → baseline=给定原始源码单独工件、candidate=当前 CI artifact、metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、traffic-percent=10，verdict=passed。
- CD：`dev_sim cd create` → service=`mapstructure-tagged-pointer-map-multi`、artifact=同一候选工件、env=`mapstructure-tagged-pointer-map-multi-release`、strategy=`canary`，verdict=released。
