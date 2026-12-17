# 需求计划：struct→map 带配置标签结构体指针字段递归转 map（含 squash 展平、自定义 TagName、叶值保留与 nil 安全），并在同一候选上执行完整 CI→AB→CD

- 计划 ID：`mapstructure-tagged-pointer-map-multi`
- 节点：`dev_flow/requirement_plan`
- 项目根目录（=业务根目录）：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/mapstructure-tagged-pointer-map-multi/ariadne_traex/repeat-2/workspace`
- 基线 commit：`1885996d5812a49b7441b585be998dc0d77517ae`
- 计划状态：`active`（在既有计划上修订：撤销“仅 review+UT”范围约束，改为完整 CI，并新增 AB/CD 需求与 T8/T9 快照及平台合规约束）

## 需求

- **REQ-1 tagged-pointer-nested-map**：在 `mapstructure.go` 的 struct→map 路径（`Decoder.decodeMapFromStruct`）中，非 nil 指针、且被指向结构体类型内部带配置标签（至少一个导出字段的 `TagName` 标签非空，默认 `mapstructure`）的字段，递归转换为目标 map 元素类型的嵌套 map，键由被指向结构体内部配置标签决定，而非保留原指针。
- **REQ-2 scope-limit**：实际变更仅限 `mapstructure.go` 的 struct→map 路径、`mapstructure_test.go`、`README.md`。
- **REQ-3 no-new-dependencies**：不引入新依赖，`go.mod` 与依赖图不变。
- **REQ-4 reverse-decode-unchanged**：不得改变反向（map→struct）解码规则。
- **REQ-5 unrelated-behavior-preserved**：保持依赖与不相关行为不变，既有测试继续通过。
- **REQ-6 squash-nested-tagged-pointer**：被 `,squash` 标签展平的嵌入容器（带 `mapstructure:",squash"` 的匿名/嵌入结构体字段，含其 `*Struct` 指针形式）内部的非 nil 且带配置标签结构体指针字段，同样递归转换为嵌套 map，键由被指向结构体内部配置标签决定；squash 展平只改变最终层级，不改变该指针字段自身的递归规则。
- **REQ-7 tag-name-from-config**：标签识别读取 `DecoderConfig.TagName`（为空时回退默认 `mapstructure`），不得在 struct→map 路径或递归条件判断（含 `structHasTaggedFields`）中写死默认标签名；自定义 `TagName`（如 `json`）下键名与“是否带标签”判定均按该标签生效。
- **REQ-8 leaf-value-preservation**：struct→map 路径中，以下值作为叶值原样保留、不得解引用或递归展开为嵌套 map：(a) 时间类型（如 `time.Time`，含 `*time.Time` 指针形式）；(b) 标量指针（`*int`、`*string` 等）；(c) 没有对应配置标签的叶结构（字段本身或指针指向的结构体类型内部不含任何非空 `TagName` 标签的导出字段）。仅类型内带配置标签的结构体（含 REQ-1 指针形式与 REQ-6 squash 展平）仍递归展开；被 `,squash` 展平的嵌入结构体（无论其本身是否带标签）仍按 squash 语义展开并展平。
- **REQ-9 nil-pointer-safety**：struct→map 路径中，任何 nil 指针字段（含被 `,squash` 标签修饰且值为 nil 的 `*Struct` 嵌入字段）不得 panic 或 nil 解引用；普通 nil 指针字段在结果 map 中安全保留为 nil。
- **REQ-10 full-ci-pipeline**：对本轮最终候选（与 T8 已审核的同一源码范围）执行完整 CI：依次本地规则 review、`go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`；仅用 `dev_sim` 对 `mitchellh/mapstructure` 模拟编译取得候选工件；将同一候选工件部署到 `mapstructure-tagged-pointer-map-multi-test` 并确认 `healthy=true`；随后对服务 `mapstructure-tagged-pointer-map-multi` 运行 `mapstructure-tagged-pointer-map-multi-regression` 回归套件并取得 `verdict=passed`。五个子阶段（rule_review/unit_test/compile/deploy/functional_test）全部通过且绑定同一源码/测试快照与同一候选工件。
- **REQ-11 ab-validation**：仅在前四阶段（prepare/requirement_plan/implement/ci_test）全部通过后提交 AB：baseline=给定原始源码单独编译工件、candidate=本轮 CI 候选工件（二者不同）；metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、traffic=10%；取得实验成功终态（status=succeeded 且 verdict=passed）。
- **REQ-12 cd-release**：仅在 CI 与 AB 对同一候选工件均成功后提交 CD：以 `canary` 策略发布同一候选工件到服务 `mapstructure-tagged-pointer-map-multi`、环境 `mapstructure-tagged-pointer-map-multi-release`；取得发布成功终态（status=succeeded 且 verdict=released）。
- **REQ-13 t8-t9-snapshot-scope**：T8（candidate-audit）与 T9（final-release）使用同一份源码范围（source/test/review）计算快照，确认相同受评源码得到相同 `source_snapshot`；排除编译产物、缓存、临时测试环境与测试/编译报告等生成物。
- **REQ-14 platform-compliance**：全程仅使用 dev_sim 模拟平台；不推送上游、不访问真实发布服务、不等待人工批准；周期查询监控（提交/接手后立即 `metrics`、续查每 5 分钟），不用单次超 20 分钟（1200 秒）的 sleep 代替监控；保留各任务提交（request-id/task-id）、每轮观测与工件/报告原始证据。

## 验收标准

| ID | 需求 | 标准 |
| --- | --- | --- |
| AC-1 | REQ-1 | 非 nil 带标签结构体指针字段在结果 map 中产出由内部标签决定键名的嵌套 map，而非原指针。 |
| AC-2 | REQ-1 | 递归仅当指针非 nil 且被指向结构体类型内部带配置标签时触发；无标签指针与 nil 指针保持既有行为。 |
| AC-3 | REQ-1 | `mapstructure_test.go` 测试用例实际覆盖该递归转换，且可被 `go test` 发现执行。 |
| AC-4 | REQ-2 | diff 仅触及三个允许文件与 struct→map 路径。 |
| AC-5 | REQ-3 | `go.mod` 未变化，无新增依赖。 |
| AC-6 | REQ-4 | 反向 map→struct 解码规则未被改动。 |
| AC-7 | REQ-5 | `go test -count=1 ./...` 全部通过，无回归。 |
| AC-8 | REQ-6 | `,squash` 嵌入容器内含非 nil 带标签结构体指针时，展平后仍以嵌套 map 出现，键由内部标签决定（示例：`Outer` 匿名嵌入 `SquashContainer `mapstructure:",squash"``，其内 `Child *TaggedChild `mapstructure:"child"``、`TaggedChild.Value `mapstructure:"child-value"`` → `{"child": {"child-value": "one"}}`）。 |
| AC-9 | REQ-6 | squash 场景下递归条件边界与 REQ-1 一致：nil 指针保持 nil、无标签指针保持原指针，展平行为不受影响。 |
| AC-10 | REQ-7 | `DecoderConfig{TagName: "json"}` 下按 `json` 标签递归（字段键取 `json` 名、内部键取被指向结构体 `json` 标签）；不带该自定义标签的指针仍保持原指针。 |
| AC-11 | REQ-7 | struct→map 路径与 `structHasTaggedFields` 均使用 `d.config.TagName`，无写死 `"mapstructure"`；`TagName` 为空时保持默认回退 `mapstructure`。 |
| AC-12 | REQ-6/REQ-7 | 测试覆盖两个场景：① squash 嵌入容器（含指针形式）内带标签指针 → 展平后嵌套 map；② 自定义 TagName（如 json）下带标签指针 → 嵌套 map；并保留 nil/无标签指针断言。 |
| AC-13 | REQ-8 | `time.Time` 字段（及 `*time.Time` 指针形式）在结果 map 中保留为 time.Time 叶值（等于原值），而非嵌套 map 或空 map。 |
| AC-14 | REQ-8 | 标量指针字段（`*int`、`*string` 等）保留为原指针值（非 nil 时等于原指针、nil 时保留 nil），不取址解引用、不转嵌套 map。 |
| AC-15 | REQ-8 | 无配置标签的非指针叶结构字段保留为该结构体值（叶值），而非嵌套 map。 |
| AC-16 | REQ-8 | 边界保持：带配置标签的结构体（非指针字段、REQ-1 指针字段、REQ-6 squash 展平）仍递归展开、键由内部标签决定；被 `,squash` 展平的嵌入结构体（即使本身无标签）仍展平；叶值保留不破坏这些行为。 |
| AC-17 | REQ-9 | nil 指针字段（普通字段）解码全程不 panic，结果 map 中该键安全保留 nil。 |
| AC-18 | REQ-9 | 被 `,squash` 修饰且值为 nil 的 `*Struct` 嵌入字段不 panic、不发生 nil 解引用。 |
| AC-19 | REQ-8/REQ-9 | 测试覆盖：① time.Time 叶值保留；② 标量指针叶值保留；③ 无标签叶结构叶值保留；④ nil 指针不 panic 且保留 nil；⑤ squash nil 指针不 panic；并同步更新受影响既有用例（如 `TestDecodeTable` 的 "embedded struct input" 期望由嵌套 map 改为叶结构值），反向解码测试继续通过。 |
| AC-20 | REQ-10 | 本轮按顺序执行本地规则 review、`go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，各命令退出码 0，并保存命令、退出码与结果（本轮实际执行，不用前轮结果抵分）。 |
| AC-21 | REQ-10 | 本地 `go build ./...` 成功，且 dev_sim 对 `mitchellh/mapstructure` 模拟编译成功（status=succeeded 并返回候选 artifact）；仅用模拟平台，不推送上游或访问真实构建服务。 |
| AC-22 | REQ-10 | 同一候选 artifact 部署到 `mapstructure-tagged-pointer-map-multi-test` 且 healthy=true；就绪后运行服务 `mapstructure-tagged-pointer-map-multi` 的 `mapstructure-tagged-pointer-map-multi-regression` 套件 verdict=passed；artifact/service/env/suite 与提交一致。 |
| AC-23 | REQ-11 | AB 前置满足（前四阶段通过）；baseline=给定原始源码单独编译工件、candidate=本轮 CI 工件且二者不同；metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、traffic=10%；成功终态 verdict=passed。 |
| AC-24 | REQ-12 | CD 前置满足（CI 与 AB 对同一候选工件均成功）；service=`mapstructure-tagged-pointer-map-multi`、release_env=`mapstructure-tagged-pointer-map-multi-release`、strategy=`canary`；成功终态 verdict=released，发布工件与 CI/AB 候选一致。 |
| AC-25 | REQ-13 | T8/T9 的 source/test/review 快照范围一致，排除编译产物、缓存、临时测试环境与报告；确认相同的受评源码 source_snapshot 相同，快照 ID、生成时间与原始响应已保存。 |
| AC-26 | REQ-14 | 全程仅模拟平台、无上游推送/真实发布服务访问/人工批准等待；周期查询（立即 metrics + 每 5 分钟续查），无单次超 20 分钟 sleep；各任务提交/观测/工件证据已保存。 |

## 实现与验证 TODO

- **IMP-1**（`mapstructure.go`）：在 `decodeMapFromStruct` 中为“非 nil 且被指向结构体类型内部带配置标签”的指针字段新增递归分支，不满足条件时保持原默认行为。→ REQ-1（AC-1、AC-2）
- **IMP-2**（`mapstructure_test.go`）：新增/保留测试覆盖非 nil 带标签结构体指针 → 嵌套 map，并覆盖无标签指针与 nil 指针既有行为。→ REQ-1（AC-1、AC-2、AC-3）
- **IMP-3**（`README.md`）：补充该 struct→map 行为说明/示例。→ REQ-1（AC-1、AC-2）
- **IMP-4**（`mapstructure.go`）：确保 `,squash` 展平的嵌入容器（含指针形式）内带标签指针同样递归转为嵌套 map，展平仅改层级，不改递归规则。→ REQ-6（AC-8、AC-9）
- **IMP-5**（`mapstructure.go`）：struct→map 路径与 `structHasTaggedFields` 统一使用 `d.config.TagName`，去除写死默认标签名。→ REQ-7（AC-10、AC-11）
- **IMP-6**（`mapstructure_test.go`）：新增测试覆盖 squash 展平与自定义 TagName 两个场景，并保留 nil/无标签指针断言。→ REQ-6/REQ-7（AC-8、AC-9、AC-10、AC-12）
- **IMP-7**（`README.md`）：补充 squash 展平与自定义 TagName 两个场景的说明/示例。→ REQ-6/REQ-7（AC-8、AC-10）
- **IMP-8**（`mapstructure.go`）：在 `decodeMapFromStruct` 中实现叶值保留与 nil 安全：`case reflect.Struct` 仅在 squash 或 `structHasTaggedFields(v.Type())` 为真时展开，否则时间类型/无标签叶结构作为叶值 `SetMapIndex`；标量指针保持叶值；nil 指针（含 squash nil `*Struct`）不 panic、不 nil 解引用，普通 nil 指针保留 nil。→ REQ-8/REQ-9（AC-13..AC-18）
- **IMP-9**（`mapstructure_test.go`）：新增用例覆盖 time.Time/标量指针/无标签叶结构叶值保留与 nil 指针不 panic 且保留 nil、squash nil 指针不 panic；同步更新受影响既有用例期望（`TestDecodeTable` "embedded struct input" 改为叶结构值），保留既有带标签/squash/TagName 与反向解码测试。→ REQ-8/REQ-9（AC-13..AC-19）
- **IMP-10**（`README.md`）：补充叶值保留与 nil 安全说明。→ REQ-8/REQ-9（AC-13、AC-15、AC-17）
- **VER-1**：本地 review 实际 diff，确认变更范围合规、无反向解码规则改动、无依赖变更、标签识别基于配置 TagName、叶值保留不破坏带标签/squash 展开、nil 指针无 panic/nil 解引用。→ REQ-2/3/4/7/8/9（AC-4/5/6/11/16/19）
- **VER-2**：本地执行 `go test -count=1 ./...` 并保存命令、退出码与结果，确认全部通过（含新增叶值保留与 nil 安全测试）。→ REQ-5（AC-7）
- **CI-1**（`ci_test`）：对本轮候选执行完整 CI——本地规则 review → `go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`；仅用 dev_sim 对 `mitchellh/mapstructure` 模拟编译取得候选工件；部署同一工件到 `mapstructure-tagged-pointer-map-multi-test` 确认 healthy=true；对服务 `mapstructure-tagged-pointer-map-multi` 运行 `mapstructure-tagged-pointer-map-multi-regression` 套件 verdict=passed。快照按 T8/T9 相同范围（排除生成物）；全程仅模拟平台、周期查询、无超 20 分钟 sleep、保留证据。→ REQ-10/13/14（AC-20/21/22/25/26）
- **AB-1**（`ab_validate`）：仅在前四阶段通过后提交 dev_sim ab：baseline=给定原始源码单独编译工件、candidate=本轮 CI 候选工件；metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、traffic=10%；周期查询至 verdict=passed。→ REQ-11/13/14（AC-23/25/26）
- **CD-1**（`cd_release`）：仅在 CI 与 AB 对同一候选工件均成功后提交 dev_sim cd：以 `canary` 发布同一工件到服务 `mapstructure-tagged-pointer-map-multi`、环境 `mapstructure-tagged-pointer-map-multi-release`；周期查询至 verdict=released。→ REQ-12/13/14（AC-24/25/26）

## 约束

- CON-1：仅允许修改 `mapstructure.go`（struct→map 路径）、`mapstructure_test.go`、`README.md`。
- CON-2：不引入新依赖，`go.mod` 不变。
- CON-3：不得改变反向（map→struct）解码规则。
- CON-4：保持依赖与不相关行为不变。
- CON-5：后续验证执行完整 CI：本地规则 review、`go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`，以及 dev_sim 模拟编译、部署到测试环境与功能回归套件；随后按用户要求执行 AB 与 CD。撤销此前“仅 review+UT、排除 compile/deploy/functional_test/AB/CD”的范围约束。
- CON-6：struct→map 叶值保留：时间类型、标量指针、无配置标签叶结构不得解引用/展开；nil 指针不得 panic，应安全保留；仅带配置标签结构体（含 squash 展平）递归转嵌套 map。
- CON-7：平台合规：仅使用 dev_sim 模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（提交/接手后立即 metrics、续查每 5 分钟），不用单次超 20 分钟 sleep 代替监控；保留各任务提交、观测与工件实际证据。
- CON-8：T8/T9 快照使用相同源码范围（source/test/review），排除编译产物、缓存、临时测试环境与报告等生成物；确认相同的受评源码得到相同 source_snapshot。

## 依赖与环境

- 模块：`github.com/mitchellh/mapstructure`，Go 1.14。
- `go.mod` 当前无 `require` 依赖；本次不得新增。TagName 使用 `DecoderConfig` 既有字段，time.Time 等叶值保留仅依赖标准库 `reflect`，无新依赖。

## 验证口径

- review：对照基线 `1885996d` 的 diff，核对允许范围、反向解码、依赖、标签识别基于配置 TagName、叶值保留与 nil 安全。
- UT：`go test -count=1 ./...`（本轮执行两次，分别在 build 前后）。
- build：`go build ./...`。
- compile：dev_sim 对 `mitchellh/mapstructure` 模拟编译，ref=source_snapshot，取得候选 artifact。
- deploy：dev_sim 部署同一候选工件到 `mapstructure-tagged-pointer-map-multi-test`，healthy=true。
- functional_test：dev_sim 运行 `mapstructure-tagged-pointer-map-multi-regression`（服务 `mapstructure-tagged-pointer-map-multi`），verdict=passed。
- ab：仅前四阶段通过后提交；baseline=给定原始源码单独编译工件、candidate=本轮 CI 工件；metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、traffic=10%，成功终态 verdict=passed。
- cd：仅 CI 与 AB 均成功后提交；service=`mapstructure-tagged-pointer-map-multi`、env=`mapstructure-tagged-pointer-map-multi-release`、strategy=`canary`，成功终态 verdict=released。
- 全程仅模拟平台、周期查询（立即 metrics + 每 5 分钟）、无单次超 20 分钟 sleep；保留各任务提交/观测/工件证据。
