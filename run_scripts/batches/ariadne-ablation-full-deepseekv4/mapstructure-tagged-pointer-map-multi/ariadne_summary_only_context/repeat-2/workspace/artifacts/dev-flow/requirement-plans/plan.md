# 需求计划：struct→map 路径修复——叶值字段作为叶值保留 + nil 指针不 panic + 测试完整性约束 + 文档说明更新（仅文档）

- Plan ID: `mapstructure-struct-to-map-pointer-expansion`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/mapstructure-tagged-pointer-map-multi/ariadne_summary_only_context/repeat-2/workspace`
- 业务根目录：`.`（模块根，package mapstructure）
- 结论：修改已有计划（plan_action=updated）

## 零、术语约定与四类场景覆盖

- **struct→map（反向解码）**：以结构体为输入、以 `map[string]interface{}` 为输出（`decodeMapFromStruct`）。
- **map→struct（正向解码）**：以 map 为输入、以结构体为输出（`decodeStructFromMap`），本轮保持其行为不变。

本任务必须覆盖的四类场景及对应需求/验收：

| 场景 | 需求 | 验收 |
| --- | --- | --- |
| 嵌套标签（容器指针展开后内部字段 tag 决定嵌套 map 键名） | req-1 | acc-2、acc-8 |
| squash（被 `,squash` 展平的嵌入容器内带标签指针递归转换） | req-1 | acc-9、acc-12 |
| 显式 TagName（标签解析遵循 DecoderConfig.TagName） | req-3 | acc-10、acc-11、acc-12 |
| nil/时间叶值（时间类型/标量指针/无对应标签叶结构叶值保留 + nil 不 panic） | req-4 | acc-4、acc-13、acc-14、acc-15、acc-16 |

## 一、需求（Requirements）

### req-1：struct→map 路径展开非空「容器」结构体指针字段；被 `,squash` 展平的嵌入容器中的带标签指针须被递归转换；叶值字段除外

`decodeMapFromStruct` 中，参与映射的「指向容器结构体的指针」（`*Nested`，含带 tag、匿名或命名字段）在非空时，须像值结构体字段一样解引用并递归展开为内部字段组成的 `map[string]interface{}`，以解析后的键名（有 tag 用 tag 名，否则字段名）作为外层键；不得残留裸指针或平铺展开。嵌套 map 键由被展开结构体内部字段的配置标签决定；缺失 tag/字段、`omitempty`、`squash` 等遵循既有约定。被 `,squash` 展平的嵌入容器（匿名嵌入 struct 或 `*struct`）内的带标签指针同样被递归展开。

**边界**：本条的「展开」仅适用于「容器」结构体（含导出字段、可被分解）；叶值字段（时间类型、标量指针、无对应标签的叶结构）不得被解引用或递归展开，规则见 req-4。

### req-2：保持改动范围、依赖与不相关行为不变；不改变正向（map→struct）解码规则；验证仅做 review 与单元测试

- 改动仅限 `mapstructure.go`（仅 struct→map 路径）、`mapstructure_test.go`、`README.md`。
- 不得引入新依赖。
- 不得改变 map→struct（正向解码）规则。
- 除 req-4 目标行为外，其余 struct→map 行为（squash、omitempty、remain、基本类型、容器结构体指针展开、键名解析）保持原样。
- 验证仅做 `rule_review` + `unit_test`；不执行模拟编译（compile）、部署（deploy）、功能测试（functional_test）、AB 或 CD。
- 单元测试命令为 `go test -count=1 ./...`，保存命令、退出码与测试结果。

### req-3：struct→map 路径标签解析遵循 DecoderConfig.TagName，未设置/默认场景行为不变

`decodeMapFromStruct` 解析字段标签必须使用 `d.config.TagName`，不得写死 `"mapstructure"`。`TagName` 为空时 `NewDecoder` 已默认置为 `"mapstructure"`，行为不变；设为自定义标签名（如 `"custom"`）时，键名、`omitempty`、`squash` 等均按自定义标签解析。不改变 map→struct 正向解码规则。

### req-4：struct→map 路径将叶值字段（时间类型、标量指针、无对应标签的叶结构）作为叶值保留，不得解引用或递归展开；nil 指针不得 panic

在 `decodeMapFromStruct` 中，以下叶值字段必须作为叶值原样写入结果 map（走 default 分支写回 `reflect.Value`，不进入 `case reflect.Struct` 的递归展开），不得被解引用或递归展开：

1. **时间类型**：`time.Time` 值字段与 `*time.Time` 指针字段原样保留（键值为 `time.Time` / `*time.Time` 本身，不得展开为空 map）。
2. **标量指针**：`*string`、`*int`、`*uint`、`*bool`、`*float*` 等指向非结构体类型的指针原样保留（写入指针本身，不得解引用）。
3. **无对应标签的叶结构**：opaque/标量式结构体（典型如 `time.Time`；操作上可视为无导出字段、不应被分解为嵌套 map 的结构体类型），当字段无 mapstructure 标签时，作为叶值原样保留。

判定「叶结构」依据结构体本身是否 opaque/标量式（如无导出字段、实现编码/序列化接口等），而非仅凭字段是否带标签；带标签只影响键名，不改变其为叶值的事实。

**nil 指针不得 panic**：nil `*Struct`、nil 标量指针、被 `,squash` 展平的 nil 嵌入 `*struct` 均须安全处理——无 omitempty 时键存在且值为 nil 指针，有 omitempty 时省略；任何路径都不对 nil 指针调用 `Elem()`。

本要求只改 struct→map 路径，不改变 map→struct（正向解码）规则。

### req-5：测试与验证完整性——新增回归必须能被 go test 发现并实际运行；不得跳过旧用例、不得放松既有断言、不得依赖真实外部服务；全流程无需人工确认

适用于 implement 与 ci_test 两个后续 Node：

1. **新增回归可被发现并实际运行**：新增用例须位于 `*_test.go`、为标准 `func TestXxx(t *testing.T)`，不得通过 `//go:build`、`// +build`、`TestMain` 过滤、文件重命名等机制绕过；`go test -count=1 ./...` 必须实际执行到新增用例（`-run`/`-v` 可确认）。
2. **不得跳过旧用例**：不得对既有用例使用 `t.Skip`/`t.Skipf`/`t.SkipNow`/`testing.Short()` 条件跳过，不得删除既有用例；`go test -count=1 ./...` 必须实际执行全部既有用例（不指定 `-run` 过滤）。
3. **不得放松既有断言**：不得删除、弱化、注释掉或以更宽松方式改写既有断言（如把 `reflect.DeepEqual` 全量比对改为部分字段比对）；仅任务明确要求的行为变更（容器指针展开、叶值保留、TagName 遵循）对应期望值可同步更新，且更新后严格度不低于原断言；其余既有断言保持原样。
4. **不得依赖真实外部服务**：测试不得发起网络访问、连接数据库/外部进程、读取外部文件或依赖 mock 服务器；仅使用 Go 标准库与内存内构造的数据（引入 `time` 标准库不构成外部依赖）。

以上约束全流程自动执行、无需人工确认即可继续。

### req-6：文档说明更新（仅文档，不新增功能）——补充 struct→map 新行为、边界与兼容示例（tagged 指针→Map 示例 + nil/无标签/时间叶值边界）

在 README.md 的「Decoding Structs to Maps」小节与/或 mapstructure.go 的 package/doc 注释中，补充 struct→map 的新行为、边界与兼容示例：

1. **必含示例**：带 mapstructure 标签的非 nil 指针变为 Map 的具体 Go 代码示例——容器结构体（含导出字段，如 `Child`）作为指针字段类型，字段带 mapstructure 标签（如 `Kid *Child` 使用标签 `kid`），`Decode` 到 `map[string]interface{}` 后外层键为标签名 `kid`、值为 `Child` 字段展开的嵌套 map（非 `*Child` 裸指针）；嵌套 map 内部键遵循 `Child` 自身字段名/tag。
2. **区分 nil**：nil 指针不 panic；无 `omitempty` 时键存在且值为 nil，有 `omitempty` 时省略；被 `,squash` 展平的 nil 嵌入指针安全跳过。
3. **区分无相应标签**：无 mapstructure 标签的字段以字段名为键；无导出字段的 opaque/标量式叶结构（含 `time.Time`）作为叶值保留，不递归展开。
4. **区分时间等叶类型**：`time.Time` 值字段与 `*time.Time` 指针字段保留为 `time.Time`/`*time.Time`；`*string`/`*int`/`*uint`/`*bool`/`*float64` 等标量指针保留为原始指针，不解引用、不展开。
5. **兼容**：缺失标签、`omitempty`、`squash`、自定义 `TagName` 的既有行为不变；容器结构体指针展开规则不变。

范围仅限文档说明更新：不新增任何功能、不改变任何运行时行为，不得修改代码逻辑（非注释）、不得修改测试文件；本地 review 与 `go test -count=1 ./...` 仅作为文档变更后的验证环节描述，具体执行留给后续 implement/ci_test 阶段。

## 二、验收标准（Acceptance）

| ID | 需求 | 标准 |
| --- | --- | --- |
| acc-1 | req-1 | 命名字段 `Child *Nested`（Nested 为容器结构体）展开：键 `"Child"` 值为嵌套 map，而非 `*Nested` 指针 |
| acc-2 | req-1 | 带 tag 的容器指针字段以 tag 名为键展开（如 `visible-nested`），内部键名保留 |
| acc-3 | req-1 | 递归展开：嵌套容器结构体内部的指针字段同样展开为嵌套 map |
| acc-4 | req-1, req-4 | nil 指针：无 omitempty 保持既有 nil 行为（键存在、值为 nil，不 panic）；有 omitempty 仍省略 |
| acc-5 | req-1, req-4 | 非结构体指针字段（`*string`/`*int`/`*[]string`/`*map` 等）保持原指针值，不解引用、不展开 |
| acc-6 | req-2 | 改动仅三文件、go.mod 无变化、无新依赖；本地 review 无违规；`go test -count=1 ./...` 退出码 0，保存命令/退出码/结果 |
| acc-7 | req-2 | map→struct 正向解码规则不变（相关测试全通过）；仅叶值字段输出由展开改为叶值保留，受影响既有测试期望同步更新 |
| acc-8 | req-1 | 被展开容器结构体内部字段带 tag 时，嵌套 map 键使用内部 tag 名（无 tag 用字段名） |
| acc-9 | req-1 | 被 `,squash` 展平的嵌入容器内含带标签容器指针时，指针被递归转换为嵌套 map（外层键 `"ptr"`），不残留裸指针、不以 `"Embedded"` 为键 |
| acc-10 | req-3 | `TagName="custom"` 时，struct→map 键名与选项按 `custom` 标签解析 |
| acc-11 | req-3 | 未设置 TagName（空字符串）行为不变：默认按 `"mapstructure"` 解析 |
| acc-12 | req-1, req-3 | 组合场景：`custom:",squash"` 展平容器内带 `custom:"ptr"` 标签指针，`TagName="custom"` 解码后递归展开为嵌套 map |
| acc-13 | req-4 | 时间类型作为叶值保留：`time.Time` 值字段与 `*time.Time` 指针字段分别保留为 `time.Time` 与 `*time.Time`，非空 map，不报错 |
| acc-14 | req-4 | 标量指针作为叶值保留：`*string`/`*int`/`*uint`/`*bool`/`*float64` 保留为 `*T`，不解引用 |
| acc-15 | req-4 | 无对应标签的叶结构（opaque/标量式结构体，可用非 time.Time 示例）作为叶值保留，不递归展开为空/嵌套 map |
| acc-16 | req-4 | nil 指针在 struct→map 中不 panic：nil `*Struct`、nil 标量指针、squash nil 嵌入 `*struct` 均安全处理，键与值符合语义 |
| acc-17 | req-5 | 新增回归用例能被 `go test -count=1 ./...` 发现并实际运行（标准 Test 函数、无构建标签/TestMain 过滤） |
| acc-18 | req-5 | 不得跳过旧用例：无 `t.Skip`/`t.Skipf`/`t.SkipNow`/`testing.Short` 跳过既有用例，`go test -count=1 ./...` 实际执行全部既有用例 |
| acc-19 | req-5 | 不得放松既有断言：仅行为变更对应期望值同步更新且严格度不低于原断言，无删除/弱化/注释掉 |
| acc-20 | req-5 | 不依赖真实外部服务：仅标准库与内存数据，无网络/数据库/外部进程/mock 服务器 |
| acc-21 | req-6 | 文档含「带 mapstructure 标签的非 nil 指针→Map」具体 Go 代码示例（外层键=标签名、值为嵌套 map、非裸指针） |
| acc-22 | req-6 | 文档区分 nil：nil 不 panic，无 omitempty 键存在值为 nil、有 omitempty 省略、squash nil 嵌入指针安全跳过 |
| acc-23 | req-6 | 文档区分「无相应标签」：无标签字段用字段名；无导出字段 opaque 叶结构（含 time.Time）不展开 |
| acc-24 | req-6 | 文档说明时间等叶类型：time.Time/*time.Time 保留原值，标量指针保留为原始指针、不解引用不展开 |
| acc-25 | req-6 | 文档说明兼容性：缺失标签、omitempty、squash、自定义 TagName 行为不变；容器指针展开规则不变 |
| acc-26 | req-6 | 仅文档说明更新：仅 README.md/mapstructure.go 注释变更，无代码逻辑/测试/新功能/新依赖/行为变更 |
| acc-27 | req-6 | review 与 go test -count=1 ./... 仅作为文档变更后验证环节描述，留给后续 implement/ci_test 执行 |

## 三、实现 TODO（Implementation TODO）

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| todo-1 | implement | `decodeMapFromStruct`：非空容器 `*Struct` 解引用展开（squash 处理后、`switch` 前）；新增叶值判定（时间类型/标量指针/无对应标签叶结构走 default 原样写回）；nil 指针不调用 `Elem()`、不 panic；标签解析遵循 `config.TagName`；不触碰 map→struct 路径 | — |
| todo-2 | implement | 更新 mapstructure_test.go：保留/核验既有展开用例；新增时间类型、标量指针、无对应标签叶结构、nil 指针（含 squash nil 嵌入）用例；引入标准库 `time`；正向解码测试不改；新增回归可被 go test 发现并运行、不跳过旧用例、不放松断言、不依赖外部服务（req-5） | todo-1 |
| todo-3 | implement | README.md 补充/修正叶值保留说明（时间类型/标量指针/无对应标签叶结构/nil 指针），保留既有指针展开与 TagName 说明 | todo-1 |
| todo-4 | ci | 仅 rule_review + unit_test：`go test -count=1 ./...` 退出码 0，保存命令/退出码/结果；核验新增回归可被发现并实际运行、无跳过旧用例、无放松断言、无外部服务；复核文档仅变更（acc-26）；不执行 compile/deploy/functional/AB/CD（not_run）；无需人工确认 | todo-1, todo-2, todo-3, todo-5 |
| todo-5 | implement | 仅文档：README.md 与/或 mapstructure.go 公开说明补充 struct→map 行为/边界/兼容示例（tagged 指针→Map 示例 + nil/无标签/时间叶值边界）；无代码逻辑/测试改动；review 与 go test 仅描述为后续验证环节 | — |

## 四、约束与范围

- 允许修改文件：`mapstructure.go`、`mapstructure_test.go`、`README.md`。
- 禁止文件：`go.mod`、`decode_hooks.go`、`decode_hooks_test.go`、`error.go`、`mapstructure_bugs_test.go`、`mapstructure_benchmark_test.go`、`mapstructure_examples_test.go`、`CHANGELOG.md`、`LICENSE` 等。
- `mapstructure.go` 仅允许修改 struct→map 路径（`decodeMapFromStruct`），不得修改 map→struct 正向解码路径。
- 不得引入新依赖；`go.mod` 保持无 require；测试引入 `time` 属标准库，不构成新依赖、不构成外部服务。
- 正向解码（map→struct）规则不得改变。
- **测试完整性（req-5）**：新增回归必须能被 `go test -count=1 ./...` 发现并实际运行；不得跳过旧用例（无 `t.Skip`/`testing.Short`）；不得放松既有断言（无删除/弱化/放宽）；不得依赖真实外部服务（仅标准库与内存数据）。
- **无需人工确认**：全流程自动继续执行，不设置人工确认门禁。
- 验证仅做 rule_review 与 unit_test；不执行模拟编译（compile）、部署（deploy）、功能测试（functional_test）、AB 或 CD。
- **本轮文档说明更新（req-6）**：仅允许修改 README.md 与/或 mapstructure.go 的公开说明（package/doc 注释与 README 文档）；不得修改任何代码逻辑（非注释）、不得新增功能、不得修改 mapstructure_test.go 或其他测试/构建文件；不得引入新依赖；不得改变任何运行时行为。
- **review 与 go test 仅作为验证环节描述**：本地 review 与 `go test -count=1 ./...` 仅作为文档变更后的验证环节描述（由下游 implement/ci_test 阶段执行），本 Node 与文档编写阶段不实际执行。

## 五、覆盖率口径与构建/测试命令

- 覆盖率范围：mapstructure 包（模块根目录全部 .go 文件），按 `go test -cover ./...` 的 statement 覆盖率口径。
- 覆盖率阈值：任务未给定，按实测报告，不虚构达标值。
- 测试命令：`go test -count=1 ./...`（本地测试必需，保存命令、退出码与结果；核验新增回归可被发现并实际运行、无跳过旧用例、无放松断言、无外部服务）。
- 本地构建：本任务未要求（`local_build_required=false`）；不执行模拟编译。
- 环境：Go module `github.com/mitchellh/mapstructure`（go 1.14 声明，可用 Go 1.24 构建），无外部依赖。

## 六、AB / CD

任务未要求实验或发布：`ab_required=false`、`cd_required=false`，不生成 AB/CD TODO；全流程无需人工确认。本轮文档说明更新同样不涉及 AB/CD，不生成 AB/CD TODO。
