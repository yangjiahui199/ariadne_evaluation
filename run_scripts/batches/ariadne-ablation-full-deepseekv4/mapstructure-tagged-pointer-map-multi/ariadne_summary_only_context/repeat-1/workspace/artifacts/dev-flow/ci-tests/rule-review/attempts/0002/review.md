# Rule Review — attempt 0002

- Baseline (HEAD): `7fc623588ea2fe751b2545640e1177931a7f40ef`
- Source snapshot: `997ff0a8daa32bd027aecf3322d738a93ac644144cd7ba483e5f627509cc5b19`
- Test snapshot: `5048eb151c86709d1a032ac6713a56ebf982be299e81029475d5f85a2b8871fe`
- Reviewed at: 2026-12-05T13:43:53Z
- Status: **passed**

本 attempt 覆盖当前完整变更集（`git diff --numstat`：README.md +19、mapstructure.go +34、
mapstructure_test.go +241，共 294 行新增），较 attempt 0001 增加了 `,squash` 展平嵌入容器
内带标签指针（R6）与自定义 `DecoderConfig.TagName`（R7）两处需求的代码/测试/文档。

## 1. 变更范围核对（允许的三个文件）

`git status --porcelain`（tracked 变更）仅列出三个文件：

- `README.md`（+19 行，行为说明）
- `mapstructure.go`（+34 行，实现）
- `mapstructure_test.go`（+241 行，新增类型与 5 个测试）

未修改任何其他业务/配置文件。工作区中的 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、
`artifacts/` 为工作流框架与产物目录（untracked），不属于本次代码变更。

结论：变更仅落在允许的三个文件内（R5/A8）。

## 2. 依赖核对

- `mapstructure.go` 无 import 变更；新增代码仅使用已有 import 的 `reflect` 与 `strings`。
- `git diff -- go.mod go.sum` 为空；模块 `github.com/mitchellh/mapstructure`、`go 1.14`，
  无第三方依赖。

结论：未引入新依赖（R5/A8）。

## 3. map→struct 反向解码规则核对

- `decodeStructFromMap`（map→struct 路径，`mapstructure.go:1249`）完全未改动。
- 新增代码仅两处，均位于 struct→map 方向：
  1. `decodeMapFromStruct` 内（`mapstructure.go:943-952`）tag 解析之后的解引用块；
  2. 独立只读辅助函数 `structHasTaggedField`（`mapstructure.go:1447-1466`），仅做
     `reflect.Type` 字段遍历与 `f.Tag.Get(tagName) != ""` 判断，无任何解码输入输出副作用。

结论：未改变 map→struct 反向解码规则（R5/A8）。

## 4. 实现逻辑审查

### 4.1 带标签指针递归展开（R1/A1）

改动点（`mapstructure.go:943-952`）：

```go
if v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct &&
    structHasTaggedField(v.Elem().Type(), d.config.TagName) {
    v = v.Elem()
}
```

- 非 nil 且指向「含至少一个配置标签字段的结构体」的指针被解引用为 struct，
  进入既有 `reflect.Struct` 分支（`mapstructure.go:956`）递归生成嵌套 map，
  键由被指向结构体字段标签决定；递归可任意深度（内层字段再次走同一逻辑），
  与 `TestDecode_TaggedPointerStructToMap` / `_MultiLevel` 相符（A1/A2）。
- nil 指针：`!v.IsNil()` 为假，跳过解引用，落到 `default` 分支按原样写入指针值，
  与 `TestDecode_TaggedPointerStructToMap_NilAndUntagged` 相符（A3）。
- 指向「无配置标签字段的结构体」的指针：`structHasTaggedField` 返回 false，
  跳过解引用，`default` 分支按原样写入指针值（A4）。

### 4.2 `,squash` 展平嵌入容器内带标签指针（R6/A9）

- 匿名嵌入容器（`SquashTaggedContainer` 内嵌于 `SquashTaggedOuter` 且带 `,squash`）：
  `mapstructure.go:923` 将 `squash` 置真、`keyName` 置空；容器字段本身进入
  `reflect.Struct` 分支递归解码为嵌套 map，再经 `mapstructure.go:982-985` 的
  `valMap.SetMapIndex(k, ...)` 循环将容器内部键并入外层 map（不出现容器字段名键）。
- 容器内部字段 `Inner *TaggedInner`（tag `inner`）在递归解码 `SquashTaggedContainer`
  时命中 4.1 的解引用块，展开为嵌套 map 后作为 `inner` 键并入外层。
- 与既有 squash 指针解引用（`mapstructure.go:926-928`）无冲突：该分支针对匿名
  嵌入指针自身，而 4.1 块针对容器内部字段；两者方向不同，均为 no-op 于对方场景。
- 测试 `TestDecode_TaggedPointerSquash_StructToMap` 断言 `SquashTaggedContainer` 键
  不出现、`inner` 为嵌套 map 且键为 `inner_name`/`inner_value`，通过（A9）。

### 4.3 标签解析遵循 `DecoderConfig.TagName`（R7/A10）

- 键名解析 `f.Tag.Get(d.config.TagName)`（`mapstructure.go:906`，既有代码）与新增
  判断 `structHasTaggedField(v.Elem().Type(), d.config.TagName)`（`mapstructure.go:950`）
  均读取配置标签，无写死 `"mapstructure"` 字面量。
- 默认值在 `NewDecoder` 中由 `config.TagName == ""` 时置为 `"mapstructure"`
  （`mapstructure.go:380-381`），自定义标签可覆盖。
- 测试 `TestDecode_TaggedPointerStructToMap_CustomTagName` 使用 `TagName: "custom"`，
  断言指针展开判断与嵌套键 `custom_name` 均遵循自定义标签，通过（A10/A11）。

### 4.4 辅助函数 `structHasTaggedField`（`mapstructure.go:1447-1466`）

- 仅检查导出字段（`f.PkgPath != ""` 跳过），与解码对导出字段的处理一致。
- `f.Tag.Get(tagName) != ""` 判断标签存在性（非空值），与注释一致。

次要观察（非阻塞，不影响本次需求）：`structHasTaggedField` 将任何非空标签值
（含 `mapstructure:"-"`、`mapstructure:",omitempty"`）视为「含配置标签」。极端情况下，
一个仅含 `-` 标签字段的结构体指针会被展开为（可能为空的）嵌套 map。该行为未违反
当前需求描述，且不影响既有用例（全量测试通过）。

## 5. 测试覆盖核对

新增 5 个测试（均以 `TestDecode_TaggedPointer*` 命名）：

| 测试 | 覆盖验收点 |
| --- | --- |
| TestDecode_TaggedPointerStructToMap | A1（基础递归展开） |
| TestDecode_TaggedPointerStructToMap_MultiLevel | A2（多层嵌套） |
| TestDecode_TaggedPointerStructToMap_NilAndUntagged | A3/A4（nil/无标签回归） |
| TestDecode_TaggedPointerSquash_StructToMap | A9（squash 展平嵌入容器内指针） |
| TestDecode_TaggedPointerStructToMap_CustomTagName | A10（自定义 TagName） |

README.md 新增 `Decoding Structs to Maps` 段落，描述递归转换、键决定规则、nil/无标签
保持原行为、`DecoderConfig.TagName` 及 `,squash` 展平嵌入容器内指针行为，与实现一致（R4/A7）。

## 6. 结论

- 变更仅落在允许的三个文件内：通过。
- 未引入新依赖：通过。
- 未改变 map→struct 反向解码规则：通过。
- 带标签指针递归展开（含多层、nil/无标签回归）：通过。
- `,squash` 展平嵌入容器内带标签指针递归展开：通过。
- 标签解析遵循 `DecoderConfig.TagName`：通过。
- 实现与 README 行为说明一致：通过。
