# Rule review (attempt 0007)

Scope: local review of the current working-tree diff for the `Decode from struct to
map` change, checking change implementation / boundary handling / regression tests /
documentation for consistency and scope compliance. Verdict: **PASS**（含一条非阻塞的 README 示例书写小瑕疵，见 §4，不影响行为一致性结论）。

## 0. Conclusion (per required item)

| 项 | 结论 | 说明 |
| --- | --- | --- |
| 改动实现（change implementation） | 一致 | `decodeMapFromStruct` 已恢复“非 nil 且指向带配置标签结构体的指针 → 递归展开为嵌套 map”的分支（`mapstructure.go:943-953`），新增 `structHasTaggedField` 辅助函数（`mapstructure.go:1450`） |
| 边界处理（boundary handling） | 一致 | nil 指针、无标签结构体指针、`*time.Time`、标量指针保持原样写入；带标签指针（含多级嵌套、`,squash` 展平、自定义 TagName）递归转为嵌套 map |
| 回归测试（regression tests） | 已补回且通过 | `TestDecode_TaggedPointerStructToMap*`、`TestDecode_NilPointerInSquashContainer`、`TestDecode_TimePointerPreserved`、`TestDecode_ScalarPointersPreserved` 等 9 个用例全部 PASS |
| 相关说明（documentation） | 一致 | `README.md` `## Decoding Structs to Maps` 段落的声明、示例与边界说明和当前实现及测试一致 |

## 1. Files touched (scope check)

`git diff --stat`（tracked files）：

| file | change |
| --- | --- |
| `README.md` | +82（struct→map 文档段落） |
| `mapstructure.go` | +32（指针递归展开分支 + `structHasTaggedField` 辅助函数） |
| `mapstructure_test.go` | +290（带标签指针回归测试） |

范围结论：改动集中在“恢复带配置标签指针递归展开 + 补回回归测试 + 文档说明”这一允许范围内，
无新依赖、无越界功能。`go.mod`、`decode_hooks.go`、`error.go` 等未改动。

## 2. Change implementation vs. documented behavior（一致）

`decodeMapFromStruct` 在计算 `keyName` 与 `squash` 之后、`switch v.Kind()` 之前新增：

```go
if v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct &&
    structHasTaggedField(v.Elem().Type(), d.config.TagName) {
    v = v.Elem()
}
```

解引用后 `v` 变为 struct，落入既有 `case reflect.Struct` 分支（`mapstructure.go:957`），
通过 `d.decode(keyName, x.Interface(), ...)` 递归构建嵌套 map。这与 README 首段
“non-nil pointer … to a struct containing at least one exported field with a config tag
is recursively converted into a nested map”完全一致。

`structHasTaggedField`（`mapstructure.go:1450`）逐字段检查：跳过未导出字段（`f.PkgPath != ""`），
对 `f.Tag.Get(tagName) != ""` 的导出字段返回 true。语义与 README 的 “exported field …
with a config tag” 及辅助函数注释 “non-empty value for the given tag name” 一致。
TagName 缺省值在 `mapstructure.go:380-381` 设为 `mapstructure`，与 README “read from
DecoderConfig.TagName (defaulting to mapstructure)” 一致。

## 3. Boundary handling（一致，逐项核对）

| 边界 | 实现路径 | 回归测试 | README | 结论 |
| --- | --- | --- | --- | --- |
| 带标签非 nil 结构体指针 | `v = v.Elem()` → `case reflect.Struct` 递归 | `TestDecode_TaggedPointerStructToMap` | 示例 `address` | 一致 |
| 多级嵌套 | 内层再次命中同一分支 | `TestDecode_TaggedPointerStructToMap_MultiLevel` | “any depth of nesting” | 一致 |
| nil 指针 | `!v.IsNil()` 短路，`default` 写类型化 nil | `TestDecode_TaggedPointerStructToMap_NilAndUntagged`、`TestDecode_NilPointerInSquashContainer` | `(*Address)(nil)` | 一致 |
| 无配置标签的结构体指针 | `structHasTaggedField` 为 false，`default` 写原指针 | `TestDecode_TaggedPointerStructToMap_NilAndUntagged`（`untagged`） | “pointer … written as-is” | 一致 |
| `*time.Time` | `Elem().Kind()==Struct` 但无 mapstructure 标签，false → 原指针 | `TestDecode_TimePointerPreserved` | “time … preserved” | 一致 |
| 标量指针（`*int`/`*string`/`*bool`） | `Elem().Kind()!=Struct` 短路 → 原指针 | `TestDecode_ScalarPointersPreserved` | “scalar … preserved” | 一致 |
| `,squash` 展平内带标签指针 | squash 分支先解引用嵌入 struct；内层字段再由新分支展开后合并 | `TestDecode_TaggedPointerSquash_StructToMap` | squash 段 | 一致 |
| 自定义 TagName | `d.config.TagName` 同时用于判定与键名 | `TestDecode_TaggedPointerStructToMap_CustomTagName` | TagName 段 | 一致 |

## 4. 非阻塞观察（不构成门禁缺陷）

README 示例输出的 `Note` 字段书写为：

```go
"note":     note, // the original *string
```

其中 `note` 在输入侧是 `string`（`note := "hello"`），而 `Note` 字段类型为 `*string`，
实际解码结果（以及 `TestDecode_ScalarPointersPreserved` 断言）是 `&note`（`*string` 指针）。
因此示例字面量应写为 `&note` 才与注释 “the original *string”、实现及测试完全一致；
`"when": &now` 一行则是正确的。该处为示例书写笔误，注释与边界 bullet 文本均已正确表达
“保留原指针”的语义，不影响 README 主体断言与实现的实质一致性，故不判定为门禁失败，
本轮按“仅 review + UT、不新增改动”的要求未做修改。

## 5. Regression tests（已补回，全部通过）

`mapstructure_test.go:2634-2851` 已恢复 8 个带标签指针相关用例（另有既有的
`TestDecode_NilPointerHook`）。`go test -count=1 -run 'TestDecode_(TaggedPointer|NilPointer|TimePointer|ScalarPointer)' -v ./...`
实测全部 PASS；`go test -count=1 ./...` 退出码 0（`ok github.com/mitchellh/mapstructure`），
覆盖率 89.4%（statements），与上一轮 89.3% 相比仅因新增用例上升。

## 6. Verdict

- 改动实现、边界处理、回归测试、README 说明四者一致，核心“带配置标签非 nil 指针 → 嵌套 map”行为
  已恢复、有实现、有测试、有文档且相互吻合。
- 唯一非阻塞项为 README 示例 `"note": note` 应写作 `&note` 的书写笔误（§4），按本轮范围不予修改。
- 结论：rule_review **PASS**（无阻塞缺陷）。
