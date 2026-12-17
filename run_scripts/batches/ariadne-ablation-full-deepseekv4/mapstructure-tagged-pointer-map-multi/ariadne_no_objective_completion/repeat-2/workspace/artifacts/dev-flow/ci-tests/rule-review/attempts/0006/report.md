# rule_review 报告（attempt 0006，turn 8 复核轮）

- 对照基线：git HEAD `99b27cd`（Benchmark baseline），baseline 快照 `a66b39f5…`
- 当前候选：source_snapshot `75bc76e8…`、test_snapshot `eda6af6b…`、review_snapshot `0fd00aa8…`（工作区内容自 attempt 0005 无变化）
- 结论：**passed**

## 变更范围核验

`git diff --name-only` 仅三文件：`mapstructure.go`、`mapstructure_test.go`、`README.md`。其余受保护路径（`decode_hooks.go`、`error.go`、`decode_hooks_test.go`、`mapstructure_benchmark_test.go`、`mapstructure_bugs_test.go`、`mapstructure_examples_test.go`、`.github`、`CHANGELOG.md`、`LICENSE`）零改动。

- `go.mod` 无差异（`git diff -- go.mod go.sum` 无输出）；无 `go.sum`；未新增任何依赖（测试仅新增标准库 `time`）。
- 未跟踪目录仅 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`，均为框架/产物目录，非交付代码改动。

## mapstructure.go struct→map 路径改动核对

仅以下四处，全部落在允许范围内：

1. `Decoder` 新增字段 `structToMap`（godoc 说明其为 struct→map 路径开关）。
2. `Decode` 入口按输出目标是否为 map 设置 `structToMap`（`getKind(...Elem()) == reflect.Map`）。
3. `decodeMapFromStruct` 内解引用守卫：仅当 `d.structToMap` 且字段为非 nil、Elem 为 struct、且 `structHasConfigTags(Elem)` 时解引用；否则保持原值。
4. 新增辅助方法 `structHasConfigTags`（仅统计导出字段且 `Tag.Get(d.config.TagName) != ""`）。

关键边界逐项确认：

- **nil 指针**：守卫含 `!v.IsNil()`，nil 指针跳过解引用，落入 `default` 分支以原指针（nil）入 map，不 panic。
- **time.Time（值）**：`case reflect.Struct` 内以 `d.structToMap && PkgPath=="time" && Name=="Time"` 直接写入原值，不递归展开为空 map。
- **time.Time（指针）**：`structHasConfigTags(time.Time)` 为 false（字段均未导出），守卫不解引用，`*time.Time` 原指针保留。
- **标量指针 / 无标签叶结构指针**：不满足「有配置标签」条件，守卫不解引用，原指针保留。
- **反向 map→struct 解码不变**：`decodePtr`、`decodeStruct`、`decodeStructFromMap` 零改动；`structToMap` 仅在顶层输出为 map 时为 true，struct→struct 中间态（顶层输出为 struct）为 false，故中间态与 map→struct 行为不变。

## mapstructure_test.go 回归用例核对

新增 7 个测试函数（追加在文件末尾，未改动/删除/削弱既有用例，无 `t.Skip`）：

1. `TestDecode_StructToMap_TaggedPointerRecurses`：多层带标签指针递归转嵌套 map。
2. `TestDecode_StructToMap_TaggedPointerExplicitTagName`：`TagName="json"` 下键名取自定义标签。
3. `TestDecode_StructToMap_LeafPointerValuesKept`：time.Time 值/指针、`*int`、`*string`、无标签叶结构指针、nil 指针均保持原值。
4. `TestDecode_MapToStruct_TaggedPointerStillFills`：反向解码护栏，确认 map→struct 规则不变。
5. `TestDecode_StructToMap_SquashTaggedPointer`：`,squash` 展平容器（值形式）内带标签指针递归展开。
6. `TestDecode_StructToMap_CombinedNestedSquashAndLeaves`：同一结构体综合嵌套（`,squash` 容器 + 自定义标签配置对象 + 时间/标量/nil 叶值）。
7. `TestDecode_StructToMap_SquashPointerTaggedPointerCustomTag`：`,squash` 展平容器（指针形式）+ `TagName="json"`。

用例断言与实现及 README 说明一致，未使用真实外部服务。

## README.md 说明核对

新增 "Decoding Structs to Maps" 小节，与实现/测试一致：

- 带 `mapstructure` 标签非 nil 指针 → 嵌套 Map 示例（`"inner": {"name": "alice"}`）。
- `DecoderConfig.TagName` 决定内部键名（如 `"json"`）。
- `,squash` 展平嵌入容器（值/指针形式）内带标签指针递归展开示例。
- 叶值兼容边界：nil 指针保持 nil 且不 panic；`time.Time`（值/`*time.Time`）保持原值不展开为空 map；无配置标签的叶结构指针保持原指针值；标量指针（`*int`）保持原指针值。
- 明确声明仅影响 struct→map 方向，map→struct 解码不变。

## 结论

交付严格落在允许范围内（仅 `mapstructure.go` struct→map 路径、`mapstructure_test.go`、`README.md`）；无新依赖；反向 map→struct 解码规则未改；nil/时间/标量叶值兼容与 `,squash`、自定义 TagName 行为符合既有约定。未发现缺陷，无需改动。
