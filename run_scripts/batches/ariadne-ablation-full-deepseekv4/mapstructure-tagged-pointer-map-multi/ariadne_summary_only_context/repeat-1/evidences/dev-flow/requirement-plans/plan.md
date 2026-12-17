# 需求计划：mapstructure struct→map 恢复实现 + 补回测试 + 文档一致

- 计划 ID：`mapstructure-tagged-pointer-map`
- 业务根目录：项目根目录（`README.md` / `mapstructure.go` / `mapstructure_test.go` 均位于根目录）
- 状态：active（上一轮『仅文档更新』造成文档与实现/测试不一致：`decodeMapFromStruct` 已回退至基线、带标签指针回归测试已撤销；本轮恢复实现、补回测试并确保文档一致）

## 目标

1. 恢复 `mapstructure.go` 的 `decodeMapFromStruct` 对带配置标签的非 nil 结构体指针的 `reflect.Ptr` 递归转换，使指针递归转换为嵌套 map（键由内部字段配置标签决定，遵循 `DecoderConfig.TagName`，支持多层嵌套与 `,squash` 场景）；nil 指针、无标签指针、时间等叶类型字段保持原有行为。
2. 在 `mapstructure_test.go` 补回带标签指针回归测试，覆盖嵌套标签、squash、自定义 TagName、nil 与时间类型叶子值等场景；测试为标准 Go 测试、可被 `go test -count=1 ./...` 发现并运行，不跳过旧用例、不放宽断言、不使用真实外部服务。
3. `README.md` 与 `mapstructure.go` 公开文档须与恢复后的实现一致（新行为、边界、兼容性、示例、三类情况区分），消除『文档声称行为但实现未实现』的不一致。

验证仅限本地 rule review 与 `go test -count=1 ./...`（恢复的回归测试与既有旧用例全部通过）；不执行模拟编译、部署、功能测试、AB 或 CD。

## 需求

| ID | 需求 | 状态 |
| --- | --- | --- |
| R1 | struct→map 路径递归展开带标签结构体指针（恢复 decodeMapFromStruct 的 reflect.Ptr 递归转换，键由内部字段配置标签决定、支持多层嵌套） | active（当前已回退至基线，需恢复） |
| R2 | nil 指针与无标签指针保持原有行为（不递归展开、不 panic） | active（随实现恢复一并验证） |
| R3 | 补回带标签指针递归展开与内部标签决定键的回归测试 | active（当前测试已撤销，需补回） |
| R4 | 文档说明 struct→map 新行为、边界与兼容性（须与恢复后的实现一致） | active |
| R5 | 交付范围与验证约束（恢复实现 + 补回测试 + 文档一致；本地 review + `go test -count=1 ./...`） | active |
| R6 | `,squash` 展平的嵌入容器中的带标签指针递归转换 | active（随实现恢复） |
| R7 | 标签解析遵循 `DecoderConfig.TagName`（不写死默认标签） | active（随实现恢复） |
| R8 | 保留时间类型、标量指针与无对应标签的叶结构（不解引用展开） | active（随实现恢复） |
| R9 | nil 指针（含 `,squash` 场景）转换不得 panic | active（随实现恢复） |
| R10 | 回归测试可被 `go test` 实际发现并运行且覆盖四类场景（嵌套标签/squash/显式 TagName/nil 与时间类型叶子值） | active |
| R11 | 不跳过旧用例、不放宽既有断言、不使用真实外部服务 | active |
| R12 | 文档给出带 `mapstructure` 标签的非 nil 指针解码为 Map 的示例（与恢复后实现一致） | active |
| R13 | 文档明确区分三类情况（nil 指针 / 无相应标签字段 / 时间等叶类型字段） | active |

## 验收标准

| ID | 验收点 | 状态 |
| --- | --- | --- |
| A1 | 非 nil 带标签结构体指针 → 嵌套 map，键为内部字段配置标签 | active（需经恢复后的实现验证） |
| A2 | 多层嵌套：嵌套 struct 内的标签指针继续递归展开 | active（需经恢复后的实现验证） |
| A3 | nil 指针保持原有行为，不 panic | active（需经恢复后的实现验证） |
| A4 | 无标签结构体指针保持原有行为（作为指针值写入，不转 map） | active（需经恢复后的实现验证） |
| A5 | 补回测试覆盖 A1/A2 并通过 | active（测试需补回） |
| A6 | 测试覆盖 A3/A4 回归并通过 | active（测试需补回） |
| A7 | 文档准确描述新行为、边界与兼容性（与恢复后的实现一致，不改变反向解码与既有规则） | active |
| A8 | 仅允许 mapstructure.go（struct→map 路径）/mapstructure_test.go/README.md 被改、无新依赖、反向解码不变、`go test -count=1 ./...` 退出码 0 且保存命令/退出码/结果、无 AB/CD | active |
| A9 | `,squash` 嵌入容器内带标签指针 → 递归展开并按 squash 展平 | active（需经恢复后的实现验证） |
| A10 | 自定义 `DecoderConfig.TagName` 时键名与展开判断均遵循自定义标签 | active（需经恢复后的实现验证） |
| A11 | 测试覆盖 A9/A10 并通过 | active（测试需补回） |
| A12 | time.Time 值/`*time.Time` 指针保留为原值，不展开为嵌套 map | active（需经恢复后的实现验证） |
| A13 | `*int`/`*string`/`*bool` 等标量指针保留为原指针值 | active（需经恢复后的实现验证） |
| A14 | 无配置标签的叶结构保留为原值，不展开为嵌套 map | active（需经恢复后的实现验证） |
| A15 | nil 指针（含 `,squash` 场景）不 panic、保留 nil 原值 | active（需经恢复后的实现验证） |
| A16 | 测试覆盖 A12/A13/A14/A15 并通过 | active（测试需补回） |
| A17 | 文档说明叶值保留（时间/标量指针/无标签叶结构）与 nil 不 panic（与恢复后实现一致） | active |
| A18 | 补回的回归测试可被 `go test` 实际发现并运行（标准 Go 测试、无隔离/无 t.Skip） | active（测试需补回） |
| A19 | 旧用例保留、断言不放宽、无真实外部服务 | active（测试需补回并遵守） |
| A20 | 文档含带 `mapstructure` 标签非 nil 指针 → Map 的完整示例（类型 + 输入 + 输出）且与恢复后实现一致 | active |
| A21 | 文档明确区分三类情况（nil / 无相应标签 / 时间等叶类型）且与恢复后实现一致 | active |

## TODO

| ID | 类型 | 文件 | 依赖 | 说明 | 状态 |
| --- | --- | --- | --- | --- | --- |
| T1 | implement | mapstructure.go | — | 恢复 decodeMapFromStruct 的 reflect.Ptr 递归转换分支（标签指针 → 嵌套 map，含 squash/自定义 TagName/叶值保留/nil 安全） | pending |
| T2 | test | mapstructure_test.go | T1 | 补回带标签指针回归测试（嵌套标签/squash/自定义 TagName/nil 与时间叶子值；标准 Go 测试、不跳过旧用例/不放宽断言/无外部服务） | pending |
| T3 | document | README.md | T1 | 确保新行为/边界/兼容性说明、非 nil 带标签指针 → Map 示例、三类情况区分与恢复后的实现一致 | pending |
| T4 | ci | artifacts/dev-flow/ci-tests/ | T2,T3 | 本地 rule review + `go test -count=1 ./...`，确认允许范围、恢复的回归测试与既有用例全部通过，保存命令/退出码/结果 | pending |

## 依赖与环境

- 模块：`github.com/mitchellh/mapstructure`，`go 1.14`，无第三方依赖。
- 构建：`go build ./...`；测试：`go test -count=1 ./...`（期望退出码 0；覆盖恢复的回归测试与既有旧用例，确认无回归）。
- 覆盖率：任务未指定阈值，报告真实覆盖率，不编造阈值。
- 前置：`artifacts/dev-flow/prepare/installation.json` 已成功（cli installed + snapshot_supported + 三处 skill installed）。

## 约束

- 允许修改 `README.md`、`mapstructure.go`（仅 decodeMapFromStruct 的 struct→map 路径）、`mapstructure_test.go`；`go.mod`、`decode_hooks.go` 等其它文件禁止修改。
- 不改变 map→struct 反向解码规则；不改变既有 struct→map 的键名/omitempty/squash/`-` 规则。
- 标签解析遵循 `DecoderConfig.TagName`（`d.config.TagName`），不写死 `"mapstructure"`。
- 时间类型（time.Time 值/指针）、标量指针与无对应配置标签的叶结构在 struct→map 中不解引用、不递归展开，作为叶子值原样保留；nil 指针转换不得 panic。
- 不跳过旧用例、不放宽既有断言、不使用真实外部服务；补回的回归测试为标准 Go 测试、可被 `go test -count=1 ./...` 发现并运行。
- 不引入新依赖（`go.mod` 不变）。
- 验证范围仅限本地 rule review + `go test -count=1 ./...`；不执行模拟编译/部署/功能测试。
- AB/CD 未要求，不生成 AB/CD TODO，不执行 AB/CD 阶段。
- 已解除上一轮的 `documentation_only`、`no_behavior_change`、`no_new_features` 约束（它们阻止代码与测试修改）。
