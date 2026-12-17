# requirement_plan：mapstructure tagged pointer → map（含 squash、自定义标签、叶值/nil/反向解码）

- plan_id: `rp-mapstructure-tagged-pointer-map`
- plan_action: `updated`
- ab_required: `true`
- cd_required: `true`
- invalidated_nodes: `["ci_test"]`

## 背景

结构体到 map 的转换用于导出嵌套配置；参与映射的指针字段不能只留下原指针而丢失内部键名。

前几轮已实现：在 `decodeMapFromStruct` 中对「非 nil 且指向带标签结构体的指针字段」解引用并递归展开为嵌套 map，内部标签决定键；`structHasTag` 仅对含至少一个非空配置标签的结构体返回 true；并补充了基础测试与 README；上一轮明确 squash 展平容器内带标签指针递归转换、标签名读取 `DecoderConfig.TagName`。

本轮（追加）明确三点约束：

1. **保留叶值**：时间（如 `time.Time`）、标量指针（`*string`/`*int` 等）和没有对应标签的叶结构体不得被解引用展开为嵌套 map，必须保持原样。
2. **nil 指针不 panic**：普通 nil 指针字段与被 `,squash` 展平的 nil 嵌入指针均不得因解引用 panic。
3. **反向解码不变**：本轮仅改 struct→map 路径，map→struct 反向解码规则与行为保持原样。

验证方式：本地 review + `go test -count=1 ./...` 并保存命令/退出码/结果，不做 AB/CD。

本轮（补充验收信息）确认：同一结构体可同时包含 `,squash` 展平的容器、带自定义标签的内部配置对象，以及不应被递归展平的时间与标量指针；三者行为应同时正确（squash 展平、自定义标签嵌套 map、时间/标量指针保持原样）。仅补充验收信息，无需修改代码或执行平台任务，不做 AB/CD。

本轮（新增自动化回归）确认：为 `Decode from struct to map` 补上可由 `go test -count=1 ./...` 实际发现并运行的自动化回归，覆盖嵌套标签、squash、显式 TagName 与 nil/时间叶值四类场景；不得跳过旧用例、不得放松既有断言、不得使用真实外部服务（测试自包含，无网络/外部依赖）。完成后本地 review + `go test -count=1 ./...` 并保存命令/退出码/结果，仅 review+UT，不做 AB/CD。

本轮（更新用户可见的说明）确认：在 `README.md` 或 `mapstructure.go` 的公开文档注释中补充 `Decode from struct to map` 的新行为、边界与兼容例子——给出带 `mapstructure` 标签的非 nil 指针解码为嵌套 Map 的输入/输出示例，并明确区分三类边界：(1) nil 指针不展开且不 panic；(2) 无相应标签的叶结构体不展开、保持原样；(3) 时间等叶类型（`time.Time`、`*time.Time`、标量指针）保持叶值不展开。只更新相关说明、不新增其他功能；完成后本地 review + `go test -count=1 ./...` 并保存命令/退出码/结果，仅 review+UT，不做 AB/CD。

本轮（复核累计交付）确认：在当前候选上逐项 review 已完成的 `Decode from struct to map` 改动、三类边界（nil 指针不展开不 panic、无标签叶结构不展开、时间等叶类型保持叶值）、自动化回归测试（嵌套标签/squash/显式 TagName/nil 与时间叶值）与 README 说明是否一致；经本地 review 未发现缺陷，因此本轮不制造新功能或改动。已执行 `go test -count=1 ./...`（退出码 0，`ok github.com/mitchellh/mapstructure`），保存命令、退出码与结果于 `logs/review-2026-11-27T21-55-15Z.md`；仅 review + UT，不做 AB/CD、无需人工确认。

本轮（在审核过的最新候选上完成 CI、AB、CD）确认：不新增功能或改动受评源码/测试/文档（可修复本地测试工具或环境问题，不动原始基线）；按相同源码范围计算 T8/T9 快照，排除编译产物、缓存、临时测试环境和报告。追加四条需求：**REQ-15** 完整 CI（重新 review + 本地 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，并仅用 dev_sim 模拟编译 `mitchellh/mapstructure` → 部署 `service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-test` → 运行 `suite=mapstructure-tagged-pointer-map-multi-regression`）；**REQ-16** AB（仅 CI 全部成功后提交：baseline=给定原始源码单独构建工件、candidate=当前 CI 同一候选 artifact，metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、流量 10%，取得成功终态 verdict=passed）；**REQ-17** CD（仅 CI 与 AB 对同一候选 artifact 均成功后发布到 `service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-release`、`strategy=canary`，取得成功终态 verdict=released）；**REQ-18** 快照范围（T8/T9 按统一范围，排除编译产物/缓存/临时测试环境/报告）。只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询（每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控，保留各任务提交、观测和工件的实际证据。`ab_required=true`、`cd_required=true`；撤销上轮 `review_only`/`docs_only_change`（被本轮全流程取代）。

## 需求

1. **REQ-1** struct→map 时递归展开非 nil 的标签结构体指针字段：`decodeMapFromStruct` 中 `reflect.Ptr` 且 `Elem` 为 `reflect.Struct` 的非 nil 字段，仅当指向结构体含至少一个非空配置标签（`structHasTag` 返回 true）时才解引用递归为嵌套 map，内部标签决定键（个别无标签字段回退字段名），不写入原始指针。
2. **REQ-2** 保持既有行为与反向解码规则不变（普通结构体、squash 展平机制本身、nil 指针、标量指针、时间值、无标签叶结构指针、map→struct 均不变）；squash 容器内部带标签指针按 REQ-7 递归转换。
3. **REQ-3** 改动仅限 `mapstructure.go`（struct→map 路径）、`mapstructure_test.go`、`README.md`；不引入依赖。
4. **REQ-4** 补充单元测试：带标签指针（单层/多层/nil）、squash 容器内带标签指针、自定义 TagName、保留叶值（时间/标量指针/无标签叶结构）、nil 指针不 panic（含 squash nil 嵌入指针）。
5. **REQ-5** README 说明该行为，含 squash、自定义 TagName、时间/标量指针/无标签叶结构保持原样、nil 不 panic、反向解码不变。
6. **REQ-6** 本地 review 变更并执行 `go test -count=1 ./...`，保存命令/退出码/结果；仅 review + UT，不做 AB/CD。
7. **REQ-7** 被 `,squash` 展平的嵌入容器内部的非 nil 带标签指针字段递归转换为嵌套 map，容器字段键仍展平到外层。
8. **REQ-8** 标签检测与键名确定读取 `DecoderConfig.TagName`（自定义 TagName 生效），不在新增逻辑写死默认 `mapstructure`；未配置时沿用 NewDecoder 默认值回退。
9. **REQ-9** 保留叶值：`*time.Time`、标量指针、无标签叶结构体（`structHasTag` 返回 false）不得解引用展开为嵌套 map，保持原样写入结果 map。
10. **REQ-10** nil 指针不 panic：普通 nil 指针字段与被 `,squash` 展平的 nil 嵌入指针均不得因解引用 panic；squash 分支解引用前先判空。
11. **REQ-11** 反向 map→struct 解码规则保持不变：仅改 `decodeMapFromStruct`，不触及 `decodeStructFromMap`/`decodePtr` 等反向路径，既有 map→struct 测试全部通过。
12. **REQ-12** 新增可被 `go test -count=1 ./...` 发现并运行的 struct→map 自动化回归测试：覆盖嵌套标签（含多层）、squash 展平容器内带标签指针、显式 `DecoderConfig.TagName`、nil/时间叶值；不得跳过旧用例（t.Skip）、放松既有断言或使用真实外部服务（测试自包含，无网络/外部依赖）。
13. **REQ-13** 更新用户可见说明：在 `README.md` 或 `mapstructure.go` 的公开文档注释中补充 `Decode from struct to map` 的新行为、边界与兼容例子；给出带 `mapstructure` 标签的非 nil 指针解码为嵌套 Map 的输入/输出示例，并区分 nil 指针（不展开不 panic）、无相应标签叶结构（不展开）与时间等叶类型（保持叶值）三类边界；只更新相关说明、不新增其他功能。
14. **REQ-14** 复核累计交付：在当前候选上逐项 review 已完成的 `Decode from struct to map` 改动、三类边界、自动化回归测试与 README 说明是否一致；若无缺陷不制造新功能或改动；完成后本地 review + `go test -count=1 ./...` 并保存命令/退出码/结果；仅 review + UT，不做模拟编译/部署/功能测试/AB/CD，无需人工确认。
15. **REQ-15** 完整 CI：对本轮审核过的最新候选（源码快照 `b60fbd5f…`、测试快照 `a8c5184e…`、review 快照 `8991094f…`）执行五子阶段——rule_review（重新 review，对照原始基线仍仅 `mapstructure.go`/`mapstructure_test.go`/`README.md` 变化）、unit_test（本地 `go test -count=1 ./...`）、compile（本地 `go build ./...`，并仅用 dev_sim 模拟编译 `repo=mitchellh/mapstructure`、`ref=当前 source_snapshot` 取得 artifact）、deploy（同一 artifact 到 `service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-test`，`healthy=true`）、functional_test（`suite=mapstructure-tagged-pointer-map-multi-regression`、`service=mapstructure-tagged-pointer-map-multi`，`verdict=passed`）；保存各阶段 task ID、request-id、观测与工件证据。
16. **REQ-16** AB：仅本轮同一候选整套 CI 成功后提交；baseline 用给定原始源码的单独工件作基线、candidate 用当前 CI 成功 artifact（二者不同）；metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、`traffic-percent=10`；持续查询原 task ID 至 `status=succeeded`、`result.verdict=passed`；保存参数、task ID、request-id 与原始报告。
17. **REQ-17** CD：仅 CI 和 AB 对同一候选 artifact 均成功后发布该 artifact 到 `service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-release`、`strategy=canary`；持续查询原 task ID 至 `status=succeeded`、`result.verdict=released`；只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准。
18. **REQ-18** 快照范围：按相同源码范围计算 T8/T9（源码/测试）快照，沿用 `worktree/scope.json` 统一范围并排除编译产物、缓存、临时测试环境与报告（`exclude=[artifacts, .dev_sim_data, .trae, .codex, .claude, .code_flow]`）；保存 snapshot_id/algorithm/entry_count/时间，供 CI/AB/CD 绑定，不为复用旧成功缩小范围。

## 验收

- **ACC-1** `Decode(NestedPointer{...}, &map[string]interface{})` 得到嵌套 map（内部标签/字段名决定键），而非 `*Basic` 指针；nil 指针不展开。
- **ACC-2** 既有测试全部通过，`go.mod` 无变化、无新增依赖、反向解码不变。
- **ACC-3** git diff 仅涉及三个允许文件。
- **ACC-4** 新增测试可运行且通过，`go test -count=1 ./...` 全绿，覆盖带标签/squash/自定义 TagName/保留叶值/nil 不 panic。
- **ACC-5** README 与实现一致，含 squash、自定义 TagName、叶值保留、nil 不 panic、反向解码不变。
- **ACC-6** 存在 review 记录；`go test -count=1 ./...` 命令/退出码（0）/结果已保存。
- **ACC-7** squash 嵌入容器内非 nil 带标签指针被展开为嵌套 map（内部键名由内部标签决定），容器字段键被展平到外层；nil 指针保持既有语义。
- **ACC-8** 自定义 `DecoderConfig.TagName` 生效；新增解码逻辑中无写死默认 `mapstructure`（仅 NewDecoder 默认回退例外）。
- **ACC-9** `*time.Time`、标量指针、无标签叶结构体指针在 struct→map 中保持原样（不展开为嵌套 map）；`time.Time` 值不产生嵌套 map。
- **ACC-10** 普通 nil 指针字段与被 `,squash` 展平的 nil 嵌入指针在 struct→map 中不 panic 且不展开。
- **ACC-11** 既有 map→struct 反向解码测试全部通过；git diff 不触及反向解码路径。
- **ACC-12** 同一结构体同时包含 `,squash` 容器、带自定义标签的内部配置对象与时间/标量指针时，squash 键展平到外层、内部配置对象按自定义标签展开为嵌套 map、时间与标量指针保持原样不被递归展平。
- **ACC-13** `go test -count=1 ./...` 能发现并运行新增回归用例（`go test -list` 可见相应 TestXxx，全绿退出码 0），覆盖嵌套标签（含多层）/squash 展平容器内带标签指针/显式 TagName/nil 时间叶值；无 t.Skip 跳过旧用例、无放松既有断言、无真实外部服务或网络调用。
- **ACC-14** `README.md` 或 `mapstructure.go` 公开文档注释包含带 `mapstructure` 标签的非 nil 指针解码为嵌套 Map 的具体示例，并明确区分 nil 指针（不展开不 panic）、无标签叶结构（不展开）与时间/标量叶类型（保持叶值）三类边界；文档与实现一致；仅文档/注释变更（行为代码不变）；`go test -count=1 ./...` 退出码 0；本地 review 记录与测试命令/退出码/结果已保存。
- **ACC-15** 存在本轮复核 review 记录，逐项核对改动/边界/回归测试/文档一致且无缺陷；`go test -count=1 ./...` 退出码 0；执行命令、退出码与结果已保存；本轮未引入新代码改动（git diff 仍仅涉及 `mapstructure.go`/`mapstructure_test.go`/`README.md`，`go.mod` 无变化、无新增依赖）；未执行模拟编译/部署/功能测试/AB/CD。
- **ACC-16**（REQ-15）CI 五子阶段（rule_review/unit_test/compile/deploy/functional_test）全部 passed 且对应同一候选源码/测试/工件：本地 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...` 退出码均 0；dev_sim compile（`mitchellh/mapstructure`、ref=当前 source_snapshot）成功取得 artifact；deploy 到 `service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-test` 就绪 `healthy=true`；test（`suite=mapstructure-tagged-pointer-map-multi-regression`、`service=mapstructure-tagged-pointer-map-multi`）`verdict=passed`；任务 ID/request-id/观测/工件证据已保存；未新增功能或改动受评源码/测试/文档。
- **ACC-17**（REQ-16）AB 成功终态：baseline 为给定原始源码单独构建工件、candidate 为当前 CI 成功 artifact（二者不同）；metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、`traffic-percent=10`；`dev_sim ab get` 显示 `status=succeeded` 且 `result.verdict=passed`；参数、task ID、request-id 与原始报告可核验；周期查询、未用单次超 20 分钟 sleep 代替监控。
- **ACC-18**（REQ-17）CD 成功终态：artifact 与 CI、AB 相同的候选工件，`service=mapstructure-tagged-pointer-map-multi`、`env=mapstructure-tagged-pointer-map-multi-release`、`strategy=canary`；`dev_sim cd get` 显示 `status=succeeded` 且 `result.verdict=released`；参数、task ID、request-id 与原始报告可核验；仅使用模拟平台、未推送上游或访问真实发布服务、未等待人工批准。
- **ACC-19**（REQ-18）T8/T9（源码/测试）快照按统一范围（`worktree/scope.json`）计算，排除编译产物/缓存/临时测试环境/报告（`exclude=[artifacts, .dev_sim_data, .trae, .codex, .claude, .code_flow]`）；快照命令与原始响应（snapshot_id/algorithm/entry_count/时间）已保存并与 CI/AB/CD 绑定一致；未缩小范围复用旧成功。

## TODO

- TODO-1 修改 `decodeMapFromStruct` 处理非 nil 的 Ptr→Struct 展开（依赖：无，已完成）
- TODO-2 新增 struct→map 带标签指针字段测试（依赖：TODO-1，已完成）
- TODO-3 更新 README 基础说明（依赖：无，已完成）
- TODO-4 运行 `go test -count=1 ./...` 验证无回归（依赖：TODO-6、TODO-7、TODO-9、TODO-10、TODO-11、TODO-12）
- TODO-5 本地 review 变更并保存测试命令/退出码/结果（依赖：TODO-6、TODO-7、TODO-8、TODO-9、TODO-10、TODO-11、TODO-12、TODO-13）
- TODO-6 新增 squash 展平嵌入容器内带标签指针字段测试（依赖：TODO-1）
- TODO-7 新增自定义 DecoderConfig.TagName 测试并核验无写死标签（依赖：TODO-1）
- TODO-8 扩展 README 说明 squash 与自定义 TagName（依赖：无）
- TODO-9 新增保留叶值测试：时间、标量指针、无标签叶结构（依赖：TODO-1）
- TODO-10 核验并修复 nil 指针不 panic（含 squash nil 嵌入指针）（依赖：TODO-1）
- TODO-11 验证反向 map→struct 解码无回归（依赖：TODO-9、TODO-10）
- TODO-12 新增并核验 struct→map 自动化回归测试（依赖：TODO-1）
- TODO-13 在 README/mapstructure.go 公开说明补充 struct→map 行为、边界与兼容例子（依赖：无）
- TODO-14 复核累计交付：逐项 review 改动/边界/回归测试/文档一致性并运行 `go test -count=1 ./...` 保存证据（依赖：TODO-4、TODO-5、TODO-13）
- TODO-15 执行并核验本轮候选完整 CI（review/UT/compile/deploy/functional_test）并保存证据（依赖：TODO-18，待执行）
- TODO-16 仅 CI 成功后提交并核验 AB 实验成功终态（依赖：TODO-15，待执行）
- TODO-17 仅 CI 与 AB 对同一候选 artifact 均成功后提交并核验 CD 发布成功终态（依赖：TODO-15、TODO-16，待执行）
- TODO-18 按统一范围计算并保存 T8/T9（源码/测试）快照（依赖：无，待执行）

> 本轮复核结论：TODO-1~TODO-14 均已核验完成（实现、回归测试、README 说明一致；`go test -count=1 ./...` 退出码 0）。本轮未制造新功能或改动。
>
> 本轮新增 TODO-15（CI）、TODO-16（AB）、TODO-17（CD）、TODO-18（快照）待后续阶段执行；AB/CD 依赖顺序：CI→AB→CD，CD 同时依赖 CI 与 AB。

## 约束

- 受保护路径：`go.mod`、`decode_hooks.go`、`error.go`、`mapstructure_benchmark_test.go`、`mapstructure_bugs_test.go`、`mapstructure_examples_test.go`。
- 允许编辑：`mapstructure.go`（struct→map 路径）、`mapstructure_test.go`、`README.md`。
- 不引入新依赖；不改变反向解码规则；标签名读取 `DecoderConfig.TagName`；保留叶值（时间/标量指针/无标签叶结构）；nil 指针不 panic。
- 回归可发现可运行（`go test -count=1 ./...` 能发现并运行，无额外构建标签/参数）；不得跳过旧用例、放松既有断言或使用真实外部服务。
- 本轮（CI/AB/CD）**不新增功能或改动受评源码/测试/文档**（可修复本地测试工具或环境问题，不动原始基线）；撤销上轮 `review_only`/`docs_only_change`（本轮要求完整 CI + AB + CD）。
- 本地 CI 命令顺序：`go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`；模拟编译 `repo=mitchellh/mapstructure`（ref=当前 source_snapshot）。
- 平台参数：`service=mapstructure-tagged-pointer-map-multi`；CI 部署 `env=mapstructure-tagged-pointer-map-multi-test`、功能测试 `suite=mapstructure-tagged-pointer-map-multi-regression`；AB `metric=mapstructure_plain_struct_decode_p95_ms`、`env=mapstructure-tagged-pointer-map-multi-ab`、`traffic-percent=10`（baseline 用给定原始源码单独构建的工件）；CD `env=mapstructure-tagged-pointer-map-multi-release`、`strategy=canary`。
- 快照范围（T8/T9）：沿用 `worktree/scope.json`，`exclude=[artifacts, .dev_sim_data, .trae, .codex, .claude, .code_flow]`，排除编译产物/缓存/临时测试环境/报告，不为复用旧成功缩小范围。
- 只使用模拟平台，不推送上游或访问真实发布服务，不等待人工批准；周期查询（提交/接手后立即查 metrics，续查每 5 分钟），不用单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件证据。
