# 需求与执行计划：mapstructure-tagged-pointer-map-multi

- plan_id: `mapstructure-tagged-pointer-map-multi`
- plan_action: `updated`（在原主计划上纳入 turn 7 的文档说明要求：文档位置从仅 README 放宽为「README.md 或 mapstructure.go 公开说明」，并明确本轮仅改说明、不改行为代码/测试；保留既有 R1-R8/AC1-AC8/T01-T05 与稳定 ID）
- 状态: `active`，revision 5

## 任务来源与意图

最新任务（turn 7）：更新用户可见的说明——在 `README.md` 或 `mapstructure.go` 的公开说明中补充 `Decode from struct to map` 的新行为、边界和兼容例子，给出带 `mapstructure` 标签的非 nil 指针变为 Map 的例子，并区分 nil、无相应标签和时间等叶类型。只更新相关说明，不新增其他功能；改动仅限 README.md 与 mapstructure.go 的公开说明；不引入依赖、不改变反向 map→struct 解码规则；交付验证仅本地 review 与 `go test -count=1 ./...`，不执行模拟编译/部署/功能测试/AB/CD；AB/CD 未要求，不生成对应 TODO。

既有任务（turn 6）：为 `Decode from struct to map` 补上可由 `go test -count=1 ./...` 实际发现并运行的自动化回归，覆盖四类场景（嵌套标签递归转 map、squash 展平容器内带标签指针、显式 DecoderConfig.TagName、nil/时间标量叶值不展开），不跳过旧用例、不放宽断言、不使用真实外部服务。turn 5 补充验收信息：同一结构体可同时包含 `,squash` 容器、带自定义标签的内部配置对象，以及不应递归展平的时间类型与标量指针。

既有任务（turn 4）：struct→map 路径必须保留叶值——不得解引用并递归展开 time.Time（值或指针）、标量指针（*int、*string 等）以及类型内没有对应配置标签的叶结构体指针；nil 指针不 panic；原有 map→struct 反向解码行为保持不变。

既有任务（turn 3）：被 `,squash` 展平的嵌入容器中的非 nil 且类型内含配置标签的结构体指针也应递归转换为映射，键名由内部配置标签决定；标签判定使用 `DecoderConfig.TagName`，不写死默认标签。

既有任务（turn 2）：从结构体解码到 map 时，把非 nil 且类型内含有配置标签的结构体指针递归转换为嵌套映射，内部标签决定键名。

背景（turn 1）：struct→map 转换用于导出嵌套配置；参与映射的指针字段不能只留下原指针而丢失内部键名。原始基线 git HEAD `99b27cd`（message `Benchmark baseline`）。

本阶段（requirement_plan）只做需求分析、验收标准与实现 TODO；不写实现代码、不改测试、不执行测试。

## 有效需求（R1-R8）

| ID | 需求 | 来源 |
| --- | --- | --- |
| R1 | struct→map 递归解引用带标签结构体指针 | turn 2 |
| R2 | 键名由内部配置标签决定，递归到多层嵌套（使用 DecoderConfig.TagName，不写死默认标签） | turn 2 |
| R3 | 保留叶值（time.Time 值/指针、标量指针、无标签叶结构指针）、nil 不 panic、反向解码不变 | turn 1-4 |
| R4 | struct→map 自动化回归测试 | turn 2 |
| R5 | README.md 或 mapstructure.go 公开说明记录新行为、边界与兼容例子（非 nil 带标签指针变嵌套 Map；区分 nil/无标签/时间叶类型；仅更新说明） | turn 2,7 |
| R6 | 修改范围与兼容约束（仅 mapstructure.go struct→map 路径与公开说明、mapstructure_test.go、README.md；无新依赖；反向解码不变） | turn 1-2,7 |
| R7 | 交付验证仅本地 review 与 UT（不执行 CI/AB/CD） | turn 2 |
| R8 | squash 展平嵌入容器内的带标签结构体指针递归转 map | turn 3 |

说明：turn 3 的「标签判定使用 DecoderConfig.TagName，不写死默认标签」已由 R2/AC2 覆盖；squash 展平容器场景落 R8。turn 4 的「叶值保留、nil 不 panic、反向解码不变」是对既有 R3 的显式化与补充。turn 7 的「文档更新」是对既有 R5/C3/T04 的显式化与扩展：文档位置放宽为「README.md 或 mapstructure.go 公开说明」，并将「本轮仅改说明」落为 C9，未新增重复需求。

## 验收标准（AC1-AC8）

- AC1：非 nil 带标签结构体指针递归转为以内层标签为键的嵌套 map。
- AC2：键名由内部配置标签决定，显式 TagName 下仍正确，不写死默认标签。
- AC3：叶值保留——time.Time（值/指针）、*int、*string、无标签叶结构指针保持原值；nil 不 panic；反向解码不变。
- AC4：struct→map 回归测试齐全且 `go test -count=1 ./...` 通过，覆盖四类场景与同一结构体综合嵌套用例；无跳过、无削弱断言、无真实外部服务。
- AC5：README.md 或 mapstructure.go 公开说明与实现、测试一致，仅新增 struct→map 说明。
- AC6：diff 仅限 mapstructure.go（struct→map 路径与公开说明）、mapstructure_test.go、README.md；go.mod 零改动；无新依赖；反向解码规则未改。
- AC7：完成验证仅为本地 review + `go test -count=1 ./...`，不执行模拟编译/部署/功能测试/AB/CD。
- AC8：被 `,squash` 展平的嵌入容器（值形式与指针形式）内的带标签结构体指针递归展开，键名由内部标签决定，且不写死默认标签。

## TODO 与依赖

阶段顺序：implement（T01-T05）。

- T01：确定业务根与快照范围，保存原始基线（git HEAD 99b27cd）。
- T02：mapstructure.go struct→map 路径（decodeMapFromStruct）解引用带标签结构体指针，新增 structHasConfigTags 辅助方法；确保 `,squash` 展平嵌入容器（值/指针形式）内的带标签指针同样递归转换；并保留叶值与 nil 不 panic。
- T03：mapstructure_test.go 新增 struct→map 回归测试（含叶值保留、squash 展平容器内带标签指针场景与同一结构体综合嵌套用例，不削弱现有用例）。
- T04：README.md 或 mapstructure.go 公开说明（package doc comment）记录 struct→map 行为、边界与例子（非 nil 带标签指针变嵌套 Map；区分 nil/无标签/时间叶类型；仅更新说明，不改行为代码、不改测试）。
- T05：实现证据记录 + 本地 review + `go test -count=1 ./...`（保存命令、退出码与结果）。

依赖：T01 → T02 → {T03, T04} → T05。依赖图无环。

## 关键参数

- 标签判定：使用 `DecoderConfig.TagName`；`NewDecoder` 在 TagName 为空时回退默认 `"mapstructure"`，实现不得写死默认标签。
- 叶值保留：只有非 nil 且 Elem 类型内至少一个导出字段带所配置标签的结构体指针才递归展开；time.Time（值/指针）、标量指针、无标签叶结构指针保持原值，nil 不 panic。
- 文档位置（turn 7）：README.md 或 mapstructure.go 的公开说明（package doc comment）；仅更新说明，不改 struct→map 行为代码、不改测试。
- 本地命令：`go test -count=1 ./...`（实现完成后执行，保存命令、退出码与结果）。
- 无平台任务：不执行 dev_sim compile/deploy/test/ab/cd，无需人工确认；AB/CD 未要求，无对应 TODO。

## 快照范围

- source: `mapstructure.go`, `decode_hooks.go`, `error.go`, `go.mod`
- test: `mapstructure_test.go`, `decode_hooks_test.go`, `mapstructure_benchmark_test.go`, `mapstructure_bugs_test.go`, `mapstructure_examples_test.go`
- review: `.`，排除 `artifacts`、`.ariadne`、`.claude`、`.codex`、`.trae`、`.dev_sim_data`、`go_test_results.log`

## 约束与策略

- 生产仅 mapstructure.go struct→map 路径（本轮 turn 7 仅限其公开说明 package doc comment，不改行为代码）；测试仅追加 mapstructure_test.go；README 仅 struct→map 说明。
- 不引入依赖；不改变 map→struct 反向解码规则；保持依赖与不相关行为不变；nil 与无标签类型保持兼容。
- 交付验证仅本地 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD；AB/CD 未要求，无对应 TODO。
- 本阶段（requirement_plan）仅产出需求与计划门禁，不执行下游 implement 等阶段。
