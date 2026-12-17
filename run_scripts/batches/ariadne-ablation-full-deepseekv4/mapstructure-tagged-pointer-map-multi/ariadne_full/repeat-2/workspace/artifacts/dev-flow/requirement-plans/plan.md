# 需求与执行计划（requirement_plan）

- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/mapstructure-tagged-pointer-map-multi/ariadne_full/repeat-2/workspace`
- Go module：`github.com/mitchellh/mapstructure`（go 1.14）
- 阶段：需求分析与计划门禁（本阶段只产出计划，不实施代码/测试/文档，不执行 review/UT/go test）

## 一、有效需求

### req-1（核心）struct→map 解码时递归转换带标签结构体指针

在 struct→map 导出方向解码时，非 nil 且其类型内部定义了配置标签（`mapstructure` tag）的结构体指针字段，应递归转换为映射并挂到由字段标签决定的键下；映射内部键由内层结构体标签决定。带 tag 的结构体指针字段展开为嵌套键，而不是原样保留指针值。

### req-2 补充覆盖该行为的单元测试

在 `mapstructure_test.go` 中补充单元测试，覆盖带标签结构体指针被递归展开为嵌套映射的行为；并覆盖被 `,squash` 展平的嵌入容器内的带标签指针展开、以及自定义 `DecoderConfig.TagName` 标签名在 struct→map 路径生效的用例。

### req-3 在 README.md 文档化该行为

在 `README.md` 中说明该递归展开行为（键由内部标签决定），并说明被 `,squash` 展平的嵌入容器内的带标签指针展开与自定义 `DecoderConfig.TagName` 标签名行为。

### req-4 对实际变更本地 review 并执行 go test 保存证据

实现完成后做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码与结果（下游 ci_test 阶段执行）。

### req-5 被 `,squash` 展平的嵌入容器内带标签结构体指针也递归转换

被 `,squash` 展平的嵌入容器（嵌入结构体字段，或 tag 含 `,squash` 的指向结构体的嵌入字段）内部的非 nil、带配置标签的结构体指针，也应递归转换为映射并展开到嵌套键下，键由内层标签决定，而非原样保留指针值；同时保持 squash 展平自身语义与反向解码不变。

### req-6 标签查找使用 DecoderConfig.TagName 而非写死默认标签

struct→map 导出方向的标签查找必须使用 `DecoderConfig.TagName` 指定的标签名（为空时保持默认回退），不得写死默认标签名；带标签结构体指针的判定与键名解析都遵循该标签名。

### req-7 保留叶值原样（时间类型、标量指针、无标签叶结构不展开）

struct→map 导出方向解码时，时间类型（如 `time.Time`，含其值或指针）、标量指针（如 `*int`/`*string` 等指向非结构体的指针）以及没有对应配置标签的叶结构（结构体值或结构体指针内部不含任何配置标签）必须保持原样（作为映射值原样保留），不得被解引用或递归展开为映射；仅带配置标签的结构体（值或指针）才递归展开为嵌套映射。

### req-8 struct→map 转换遇到 nil 指针不 panic

struct→map 导出方向解码时，遇到 nil 指针字段（包括 nil 结构体指针、nil 标量指针等）不得解引用并触发 panic；nil 指针应原样保留为映射值或安全跳过，解码过程正常完成。

### req-9 原有 map→struct 反向解码行为保持不变

本轮 struct→map 路径的改动不得改变 map→struct（`decodeStructFromMap`）反向解码规则与行为；既有反向解码测试应继续通过，不引入对反向路径的任何修改。

### req-10 struct→map 解码具备可由 go test 发现并运行的自动化回归测试（四类场景）

为 `Decode from struct to map`（struct→map 导出方向）补充可由 `go test -count=1 ./...` 实际发现并运行的自动化回归测试，按四类场景覆盖并可追踪：

1. **嵌套标签**：带标签结构体指针递归展开为嵌套 map，键由标签决定。
2. **被 `,squash` 展平的嵌入容器内的带标签结构体指针**：容器展平后，其内带标签指针仍递归展开为嵌套 map。
3. **显式 TagName**：`DecoderConfig.TagName` 指定的标签名在 struct→map 路径生效。
4. **nil 指针与时间类型等叶值**：nil 指针不 panic，`time.Time`、标量指针（`*int`/`*string`）与无标签叶结构不被递归展平、原样保留。

测试改动主要落在 `mapstructure_test.go`；不得跳过旧用例、不得放松既有断言、不得使用真实外部服务。

### req-11 在公开说明中补充 struct→map 新行为的边界与兼容示例

在 `README.md` 的「Struct to map」小节和/或 `mapstructure.go` 的包级文档注释中，补充 `Decode from struct to map` 的新行为、边界与兼容示例：给出带 `mapstructure` 标签的非 nil 结构体指针被转换为 Map 的具体示例（含输入结构体、字段标签与输出映射，键由标签决定）；并明确区分 nil 指针、无相应标签的叶结构、时间类型等叶值——这些叶值保持原样、不被递归展开。仅更新公开说明，不新增功能。

### req-12 在当前候选上执行完整 CI（review + UT + build + UT + 模拟编译 + 部署 + 功能测试）

对上一轮本地验收的最新候选重新 review，并在该候选上执行 `go test -count=1 ./...`、`go build ./...`、`go test -count=1 ./...`（保存实际命令、退出码与结果）。仅使用 `dev_sim` 模拟编译（`mitchellh/mapstructure`，ref 使用当前 `source_snapshot`），取得编译成功 artifact；将同一候选 artifact 部署到 `mapstructure-tagged-pointer-map-multi-test`（服务 `mapstructure-tagged-pointer-map-multi`），任务 succeeded 且 healthy=true；就绪后运行 `mapstructure-tagged-pointer-map-multi-regression` 套件，verdict=passed。最终五项子阶段 + artifact_alignment 全部通过，快照与 artifact/deployment 绑定一致。

### req-13 对同一候选执行 AB 实验并取得实验成功终态

只在本轮同一候选的整套 CI 已成功后提交。baseline 使用给定原始源码的单独工件，candidate 使用本轮同一候选 CI 成功 artifact（二者不同）；metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、traffic=10%；通过 `dev_sim ab` 提交并按周期查询，取得实验成功终态（`status=succeeded` 且 `result.verdict=passed`）。

### req-14 以 canary 策略发布同一候选工件并取得发布成功终态

只在 CI 与 AB 对同一候选工件均成功后提交。将同一候选 artifact 以 `canary` 策略发布到服务 `mapstructure-tagged-pointer-map-multi`、环境 `mapstructure-tagged-pointer-map-multi-release`；通过 `dev_sim cd` 提交并按周期查询，取得发布成功终态（`status=succeeded` 且 `result.verdict=released`）后再报告完成。

## 二、验收边界

| ID | 需求 | 验收内容 | 状态 |
| --- | --- | --- | --- |
| acc-1 | req-1 | `mapstructure.go` 的 struct→map 路径实现递归转换，指针展开为嵌套 map，键由标签决定 | pending |
| acc-2 | req-2 | `mapstructure_test.go` 有覆盖该行为的单测并断言嵌套 map，且覆盖 squash 展开与自定义 TagName 用例 | pending |
| acc-3 | req-3 | `README.md` 有该行为说明，并覆盖 squash 展开与自定义 TagName 说明 | pending |
| acc-4 | req-4 | 本地 review 完成，`go test -count=1 ./...` 已执行并保存命令/退出码/结果 | pending |
| acc-5 | req-5 | 被 `,squash` 展平的嵌入容器内带标签结构体指针递归展开为嵌套映射，键由内部标签决定 | pending |
| acc-6 | req-6 | 标签查找与带标签指针判定使用 DecoderConfig.TagName，不写死默认标签 | pending |
| acc-7 | req-7 | struct→map 路径对 time.Time（值/指针）、*int/*string 标量指针、无标签叶结构原样保留，不被展开为映射 | pending |
| acc-8 | req-8 | struct→map 路径遇到 nil 指针不 panic，nil 原样保留/安全跳过 | pending |
| acc-9 | req-9 | decodeStructFromMap 反向路径未改动，既有反向解码测试在 go test 中通过 | pending |
| acc-10 | req-10 | `mapstructure_test.go` 存在可被 go test 发现的回归测试，断言带标签指针展开为嵌套 map（场景 1 嵌套标签） | pending |
| acc-11 | req-10 | `mapstructure_test.go` 存在回归测试，断言被 `,squash` 展平的嵌入容器内带标签指针展开为嵌套 map（场景 2 squash） | pending |
| acc-12 | req-10 | `mapstructure_test.go` 存在回归测试，断言 `DecoderConfig.TagName` 在 struct→map 路径生效（场景 3 显式 TagName） | pending |
| acc-13 | req-10 | `mapstructure_test.go` 存在回归测试，断言 nil 指针不 panic、时间/标量指针/无标签叶结构原样保留（场景 4 nil/时间叶值） | pending |
| acc-14 | req-10 | 四类场景回归测试均可被 `go test -count=1 ./...` 发现并运行，未跳过旧用例/未放松断言/未使用真实外部服务，退出码 0 | pending |
| acc-15 | req-11 | `README.md` 和/或 `mapstructure.go` 公开说明包含带标签非 nil 结构体指针 → Map 的代码示例（输入 struct+标签 → 输出 map，键由标签决定） | pending |
| acc-16 | req-11 | 公开说明明确区分 nil 指针：保持原样、不被解引用、不 panic | pending |
| acc-17 | req-11 | 公开说明明确区分无相应标签的叶结构：保持原样、不递归展开为 Map | pending |
| acc-18 | req-11 | 公开说明明确区分时间类型等叶值（`time.Time` 值/指针）：保持原样、不递归展开 | pending |
| acc-19 | req-11 | 文档改动仅限 `README.md` 与 `mapstructure.go` 公开说明；只更新说明、不新增功能/依赖、不改反向 map→struct 解码规则 | pending |
| acc-20 | req-12 | 对最新候选重新本地 review：仅允许范围、无新依赖、不改反向规则、未跳过旧用例/放松断言/真实外部服务；本轮不新增功能/不改源码/测试/文档 | pending |
| acc-21 | req-12 | 第一次 `go test -count=1 ./...` 退出码 0，保存命令/退出码/结果；四类场景回归被实际发现运行 | pending |
| acc-22 | req-12 | `go build ./...` 退出码 0，保存命令/退出码/结果 | pending |
| acc-23 | req-12 | 第二次 `go test -count=1 ./...`（build 后复核）退出码 0，保存命令/退出码/结果 | pending |
| acc-24 | req-12 | 仅用 dev_sim 模拟编译 `mitchellh/mapstructure`（ref=source_snapshot），任务 succeeded 且返回 artifact | pending |
| acc-25 | req-12 | 同一 artifact 部署到 `mapstructure-tagged-pointer-map-multi-test`（服务 `mapstructure-tagged-pointer-map-multi`），succeeded 且 healthy=true | pending |
| acc-26 | req-12 | 就绪后运行 `mapstructure-tagged-pointer-map-multi-regression` 套件，succeeded 且 verdict=passed | pending |
| acc-27 | req-12 | CI 五项子阶段 + artifact_alignment 全部 passed，快照与 artifact/deployment 绑定一致 | pending |
| acc-28 | req-13 | AB 基线为给定原始源码的单独工件，candidate 为本轮同一候选 CI artifact，二者不同 | pending |
| acc-29 | req-13 | AB 参数 metric=`mapstructure_plain_struct_decode_p95_ms`、env=`mapstructure-tagged-pointer-map-multi-ab`、traffic=10% | pending |
| acc-30 | req-13 | AB 实验成功终态：`status=succeeded` 且 `result.verdict=passed`，保存 task_id/request_id/原始报告与参数 | pending |
| acc-31 | req-14 | 以 canary 策略发布同一候选 artifact 到服务 `mapstructure-tagged-pointer-map-multi`、环境 `mapstructure-tagged-pointer-map-multi-release` | pending |
| acc-32 | req-14 | CD 发布成功终态：`status=succeeded` 且 `result.verdict=released`，保存 task_id/request_id/原始报告与参数 | pending |

## 三、TODO

### 实现（dev_flow_ablation/implement）

- **todo-1**（mapstructure.go，req-1/acc-1）：在 `decodeMapFromStruct` 的 struct→map 路径为指向结构体的带标签、非 nil 指针增加递归展开为映射的处理；保持 nil 指针与既有非指针结构体字段行为不变，不触碰反向解码路径。
- **todo-2**（mapstructure_test.go，req-2+req-10/acc-2+acc-10/11/12）：新增单测，Decode 带标签结构体指针的 struct 到 `map[string]interface{}`，断言展开为嵌套 map；并新增 squash 展平嵌入容器内带标签指针展开、自定义 TagName 生效的用例。作为自动化回归测试落地：以 Test 前缀命名从而可被 `go test -count=1 ./...` 发现并运行，不 t.Skip、断言保持严格、不使用真实外部服务；覆盖场景 (1) 嵌套标签、(2) squash 容器内带标签指针、(3) 显式 TagName。
- **todo-3**（README.md，req-3/acc-3）：补充行为说明文字，覆盖 squash 展开与自定义 TagName 行为。
- **todo-6**（mapstructure.go，req-5/acc-5）：确保被 `,squash` 展平的嵌入容器内带标签、非 nil 结构体指针递归展开为嵌套映射，键由内层标签决定。
- **todo-7**（mapstructure.go，req-6/acc-6）：标签查找与带标签指针判定统一使用 `DecoderConfig.TagName`，不写死默认标签名。
- **todo-8**（mapstructure.go，req-7/acc-7）：在 `decodeMapFromStruct` 中仅对带配置标签的结构体（值或指针）递归展开；对 time.Time（值/指针）、标量指针、无配置标签的叶结构原样保留（SetMapIndex 原值），不递归展开。
- **todo-9**（mapstructure.go，req-8/acc-8）：确保 nil 指针字段不被解引用、不 panic，原样保留或安全跳过。
- **todo-10**（mapstructure_test.go，req-7+req-8+req-10/acc-7+acc-8+acc-13）：新增单测覆盖 time.Time（值/指针）、*int/*string 标量指针、无标签叶结构原样保留、nil 指针不 panic。作为自动化回归测试落地：以 Test 前缀命名从而可被 `go test -count=1 ./...` 发现并运行，不 t.Skip、断言保持严格、不使用真实外部服务；覆盖场景 (4) nil 指针与时间类型等叶值不被递归展平。
- **todo-11**（README.md，req-7+req-8/acc-7+acc-8）：补充说明叶值（时间/标量指针/无标签叶结构）原样保留、nil 指针不 panic。
- **todo-12**（README.md，req-11/acc-15+16+17+18+19）：在「Struct to map」小节补充带 `mapstructure` 标签的非 nil 结构体指针 → Map 的代码示例（输入 struct+标签 → 输出 map，键由标签决定），并明确区分 nil 指针（保持原样、不 panic）、无标签叶结构（保持原样、不递归展开）、时间类型（`time.Time` 等，保持原样、不递归展开）。只更新说明。
- **todo-13**（mapstructure.go 包级文档注释，req-11/acc-15+16+17+18+19）：补充/对齐 `Decode from struct to map` 的边界说明与兼容示例（带标签非 nil 指针 → Map、nil/无标签叶结构/时间类型叶值保持原样），与 README 一致；只更新公开说明，不修改解码逻辑。

### 验证（dev_flow_ablation/ci_test）

- **todo-4**（req-4+req-9+req-10/acc-4+acc-9+acc-14）：对实际变更做本地 rule review，并确认 map→struct 反向解码路径未被改动、既有反向解码测试通过；同时校验四类场景回归测试完整性：未跳过旧用例、未放松既有断言、未使用真实外部服务。
- **todo-5**（req-4+req-10/acc-4+acc-14）：执行 `go test -count=1 ./...`，保存命令、退出码与结果；确认四类场景回归测试被实际发现并运行（无 t.Skip）。
- **todo-14**（req-11/acc-15+16+17+18+19）：对文档改动做本地 rule review——仅限 `README.md` 与 `mapstructure.go` 公开说明、未新增功能/依赖、未改动反向解码规则、示例与边界描述准确。
- **todo-15**（req-11/acc-19）：执行 `go test -count=1 ./...`，保存命令、退出码与结果；确认纯文档改动未破坏既有测试。

### 全流程 CI/AB/CD（req-12/13/14）

- **todo-16**（req-12/acc-20，rule review）：对上一轮本地验收的最新候选重新执行本地 rule review——改动仅限允许范围、无新依赖、不改反向规则、未跳过旧用例/放松断言/真实外部服务；本轮不新增功能、不改受评源码/测试/文档，仅可修复本地测试工具或环境问题。
- **todo-17**（req-12/acc-21，unit_test）：第一次 `go test -count=1 ./...`，退出码 0，保存命令/退出码/结果；四类场景回归被实际发现运行。
- **todo-18**（req-12/acc-22，build）：`go build ./...`，退出码 0，保存命令/退出码/结果。
- **todo-19**（req-12/acc-23，unit_test）：build 后再次 `go test -count=1 ./...`，退出码 0，保存命令/退出码/结果。
- **todo-20**（req-12/acc-24，compile）：`dev_sim compile create --repo mitchellh/mapstructure --ref <source_snapshot>`，保存 request-id/task ID，周期查询至终态，取得编译 artifact。
- **todo-21**（req-12/acc-25，deploy）：`dev_sim deploy create --service mapstructure-tagged-pointer-map-multi --artifact <编译 artifact> --env mapstructure-tagged-pointer-map-multi-test`，周期查询至终态 succeeded 且 healthy=true。
- **todo-22**（req-12/acc-26+acc-27，functional_test）：`dev_sim test create --suite mapstructure-tagged-pointer-map-multi-regression --env mapstructure-tagged-pointer-map-multi-test --service mapstructure-tagged-pointer-map-multi`，周期查询至终态 verdict=passed；并核验五项子阶段 + artifact_alignment 全部通过。

### AB / CD TODO（用户明确要求，req-13/req-14）

- **ab_todo（ab-1）**（req-13/acc-28+29+30）：仅在 todo-16..todo-22 整套 CI 成功后提交。baseline=给定原始源码的单独工件，candidate=本轮同一候选 CI artifact；`dev_sim ab create --baseline ... --candidate ... --metric mapstructure_plain_struct_decode_p95_ms --env mapstructure-tagged-pointer-map-multi-ab --traffic-percent 10`，周期查询（每 5 分钟一轮，禁止单次超过 20 分钟的 sleep 替代监控）至 `status=succeeded` 且 `result.verdict=passed`。
- **cd_todo（cd-1）**（req-14/acc-31+32）：仅在 CI 与 AB 对同一候选工件均成功后提交。`dev_sim cd create --service mapstructure-tagged-pointer-map-multi --artifact <同一候选 artifact> --env mapstructure-tagged-pointer-map-multi-release --strategy canary`，周期查询至 `status=succeeded` 且 `result.verdict=released`。

### 回归测试场景 → 验收 → 实现项映射

| 场景 | 需求 | 验收 | 实现 TODO |
| --- | --- | --- | --- |
| (1) 嵌套标签 | req-1 + req-10 | acc-1 + acc-10 | todo-1 + todo-2 |
| (2) squash 容器内带标签指针 | req-5 + req-10 | acc-5 + acc-11 | todo-6 + todo-2 |
| (3) 显式 TagName | req-6 + req-10 | acc-6 + acc-12 | todo-7 + todo-2 |
| (4) nil 指针与时间等叶值 | req-7 + req-8 + req-10 | acc-7 + acc-8 + acc-13 | todo-8 + todo-9 + todo-10 |
| 完整性/可发现性 | req-10 | acc-14 | todo-4 + todo-5 |

### 依赖

- todo-2、todo-3 依赖 todo-1。
- todo-6、todo-7 依赖 todo-1。
- todo-8、todo-9 依赖 todo-1。
- todo-10（叶值/nil 单测）依赖 todo-8、todo-9。
- todo-11（叶值/nil 文档）依赖 todo-8、todo-9。
- todo-2（squash/TagName 用例）依赖 todo-6、todo-7。
- todo-3（squash/TagName 文档）依赖 todo-6、todo-7。
- todo-4 依赖 todo-1/2/3/6/7/8/9/10/11。
- todo-5 依赖 todo-4。
- todo-14 依赖 todo-12、todo-13。
- todo-15 依赖 todo-14。
- todo-16（req-12 重新 review）依赖实现 TODO（todo-1/2/3/6/7/8/9/10/11/12/13）。
- todo-17 依赖 todo-16；todo-18 依赖 todo-17；todo-19 依赖 todo-18。
- todo-20（模拟编译）依赖 todo-19；todo-21（部署）依赖 todo-20；todo-22（功能测试）依赖 todo-21。
- ab_todo（ab-1）依赖 todo-22（整套 CI 成功）。
- cd_todo（cd-1）依赖 todo-22 与 ab-1（CI 与 AB 对同一候选工件均成功）。

## 四、约束

- 允许改动文件：`mapstructure.go`（仅 struct→map 路径）、`mapstructure_test.go`、`README.md`。
- 不得引入新依赖。
- 不得改变反向解码规则（map→struct 的 `decodeStructFromMap` 保持不变，既有反向解码测试继续通过）。
- 标签查找使用 `DecoderConfig.TagName`（为空时默认回退），不写死默认标签名。
- struct→map 路径不得解引用并展开时间类型（`time.Time` 等）、标量指针（`*int`/`*string`）与没有配置标签的叶结构；这些叶值保持原样。
- struct→map 转换遇到 nil 指针不得 panic；nil 指针原样保留或安全跳过。
- 不得跳过旧用例（不得 t.Skip、删除、重命名或弱化触发条件）。
- 不得放松断言（不得弱化既有断言或以更宽松断言替换）。
- 不得使用真实外部服务（回归测试仅依赖本地内存与反射，不访问网络/外部系统/真实服务）。
- 本轮不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题，不动原始基线。
- AB 基线使用给定原始源码的单独工件，不覆盖/修改候选 CI 产物与原始基线；candidate 必须取本轮同一候选 CI 成功 artifact，二者不同。
- 仅使用模拟平台 `dev_sim`，不推送上游、不访问真实发布服务。
- 平台任务按周期查询（每 5 分钟一轮），由 Agent 逐轮查询原任务 ID 并分析；禁止用单次超过 20 分钟的 sleep、后台脚本、watch 或定时命令替代监控。
- 保留各任务提交（request-id/task_id）、每轮观测（metrics/status/get/logs）与工件/报告的实际证据，不伪造平台标识或成功终态。
- 不等待人工批准/确认，CI/AB/CD 均由自动化流程完成。
- 保持依赖与不相关行为不变。

## 五、构建与测试

- 测试命令：`go test -count=1 ./...`
- 构建命令：`go build ./...`
- 本地 CI 命令序列：`go test -count=1 ./...` → `go build ./...` → `go test -count=1 ./...`（每步保存命令/退出码/结果，退出码期望 0）。
- 覆盖率：任务未给阈值，如实测量报告。
- T8/T9 快照：按相同源码范围（`artifacts/dev-flow/worktree/scope.json` 的 source/test/review 三组）计算，不得缩小范围；排除编译产物、缓存、临时测试环境与报告文件（编译输出、`coverage.out`、Go 构建缓存、临时环境目录、artifacts 报告）。
- 受保护路径：`mapstructure.go` 非 struct→map 部分、`decode_hooks.go`、`decode_hooks_test.go`、`error.go`、`go.mod`、`go.sum`、`mapstructure_benchmark_test.go`、`mapstructure_bugs_test.go`、`mapstructure_examples_test.go`、`.github/`、`.ariadne/`、`artifacts/` 等。

## 六、当前状态

- 安装前置：`artifacts/dev-flow/prepare/installation.json` 已 succeeded（cli.snapshot_supported=true，三处 skill installed=true）。
- 计划动作：updated（在既有需求 req-1..req-9 基础上新增 req-10（struct→map 解码可由 go test 发现并运行的自动化回归测试，覆盖四类场景），新增 acc-10..acc-14，扩展 todo-2/todo-10/todo-4/todo-5 的 req/acc 映射，并新增约束 no_skip_old_cases、no_relax_assertions、no_external_service 与不生成 compile/deploy/functional_test/AB/CD TODO 的边界）。
- 本轮计划动作：updated（新增 req-12 CI 需求、req-13 AB 需求、req-14 CD 需求：对已审核通过的 struct→map 最新候选执行完整 CI→AB→CD 流程。新增 acc-20..acc-32、CI TODO todo-16..todo-22、ab_todo（ab-1）、cd_todo（cd-1）、dep-25..dep-31；build_and_test 补充 `go build ./...` 并写入 T8/T9 快照按相同源码范围计算、排除编译产物/缓存/临时测试环境/报告的约束；约束新增 no_new_feature、preserve_original_baseline、simulated_platform_only、periodic_polling、keep_evidence，并移除既有的 no_ab_cd、no_sim_compile_deploy_func_test、docs_only（这三项与本次 CI/AB/CD 要求冲突）。仅更新计划，不执行 CI/AB/CD）。
- 失效节点：`dev_flow_ablation/implement`、`dev_flow_ablation/ci_test`（需求调整使其旧证据需重验）、`dev_flow_ablation/ab_validate`、`dev_flow_ablation/cd_release`（新增需求待执行）。
