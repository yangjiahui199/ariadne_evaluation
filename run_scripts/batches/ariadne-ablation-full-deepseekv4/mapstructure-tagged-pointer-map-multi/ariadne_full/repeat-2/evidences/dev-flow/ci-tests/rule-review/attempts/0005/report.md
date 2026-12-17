# rule_review 本地审查报告（attempt 0005，公开说明轮次）

- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/mapstructure-tagged-pointer-map-multi/ariadne_full/repeat-2/workspace`
- 模块：`github.com/mitchellh/mapstructure`
- 阶段：rule_review（本地规则审查；本轮仅 review 与 UT，compile/deploy/functional_test/artifact_alignment/AB/CD 不执行）
- 结论：**passed**

## 1. 审查范围与方法

- `git diff --name-only` → 仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` 三个文件（`git status` 亦只列出这三个已修改文件；`.ariadne/.claude/.codex/.trae/artifacts` 为未跟踪目录，不属于本轮变更）。
- 用 `dev_sim snapshot` 重算三组快照并比对基线：
  - `source_snapshot = a19e775e24bc51e60d733e6c7cb384a36a56362f9efeea324104fde54269bc5e`
  - `test_snapshot = fecf4f9d7e49c63b481f8904f9da72845550b2d67ff213342f6175ae0f9a3224`
  - `review_snapshot = db2efca172e62ffdfaf25a9ab19647ff68ef4fb1a26296f885ae688736905593`
  - `baseline_snapshot = c110392de269e029ebbc695f9a9c55b4da52d993150bffa2a40336d3948be226`（82 项一致，新增/删除 0，内容变化仅上述 3 文件）。
- 本轮焦点为公开说明（req-11/acc-15..acc-19）：README.md 的「Struct to map」小节与 mapstructure.go 包级文档注释的「Struct to Map」小节。

## 2. 公开说明改动范围核查

| 检查项 | 结果 |
| --- | --- |
| 文档改动仅限 `README.md` 与 `mapstructure.go` 公开说明（不触碰 forbidden 路径） | passed |
| 说明只更新、不新增功能（文档 hunk 无任何代码/逻辑改动） | passed |
| 未引入新依赖（`go.mod` 无 diff；`go.sum` 不存在；测试新增 import 仅为标准库 `time`） | passed |
| 未改变反向 map→struct 解码规则（`decodeStructFromMap` / `decodePtr` 未在 diff 中） | passed |

说明：本次 `git diff` 整体还包含 `mapstructure.go` 的 struct→map 功能实现（`decodeMapFromStruct` 的 squash nil 跳过、无标签叶结构保留、`reflect.Ptr` 递归展开，及新增 helper `structHasMapstructureTags`）与 `mapstructure_test.go` 的回归用例，这些来自更早轮次（req-1/req-2/req-5..req-10），是文档所描述行为的实现主体，且全部落在允许范围（`mapstructure.go` 仅 struct→map 路径 + `mapstructure_test.go`）内；本轮 req-11 的文档改动本身为纯说明，未新增任何功能/逻辑。

## 3. 示例正确性核对（README.md「Struct to map」）

README 示例：

```go
type Inner struct { Value string `mapstructure:"value"` }
type Plain struct { A int; B string }   // 无标签 → 叶值
type Outer struct {
    Tagged *Inner    `mapstructure:"tagged"` // 非 nil 带标签指针 → 嵌套 map
    Empty  *Inner    `mapstructure:"empty"`  // nil 指针 → 原样保留
    Leaf   Plain     `mapstructure:"leaf"`   // 无标签叶结构 → 原样保留
    When   time.Time `mapstructure:"when"`   // 时间值 → 原样保留
}
```

示例声称的等价结果：

```go
map[string]interface{}{
    "tagged": map[string]interface{}{"value": "foo"},
    "empty":  (*Inner)(nil),
    "leaf":   Plain{A: 1, B: "x"},
    "when":   when,
}
```

与实现逐项对照：

- `Tagged`：非 nil、`Elem().Kind()==Struct` 且 `structHasMapstructureTags(*Inner)==true`（`Value` 有 `mapstructure:"value"`）→ 命中 `case reflect.Ptr` 递归解码为嵌套 map，键 `"value"` 由内层标签决定。**示例正确**。
- `Empty`：nil → `case reflect.Ptr` 先 `v.IsNil()` 短路，`SetMapIndex` 原样保留为 `(*Inner)(nil)`，不 `Elem()` 解引用、不 panic。**示例正确**。
- `Leaf`：`case reflect.Struct`，非 squash、默认 `Decode` 无 DecodeHook、`structHasMapstructureTags(Plain)==false` → 原样保留 `Plain{A:1,B:"x"}`。**示例正确**。
- `When`：`time.Time` 为 struct，其字段全部未导出（`PkgPath!=""`），`structHasMapstructureTags(time.Time)==false` → 原样保留时间值。**示例正确**。

四类叶值（nil 指针、无标签叶结构、时间类型值/指针）均被明确区分并保持原样、不被递归展开，与实现一致。mapstructure.go 包级注释的 `Inner/Outer` 示例（`{"inner": {"value": "foo"}}`）与 README 一致，键由内层标签决定。

## 4. 标签名与 squash 语义

- 文档声明标签名由 `DecoderConfig.TagName` 控制（默认 `mapstructure`）；实现中 `NewDecoder` 在 `config.TagName==""` 时回退为 `"mapstructure"`（`mapstructure.go:413-414`），keyName 解析（`mapstructure.go:939`）与 `structHasMapstructureTags`（`mapstructure.go:1086`）均使用 `d.config.TagName`，未写死默认名。**与文档一致**。
- 文档声明 `,squash` 展平的嵌入容器内非 nil 带标签结构体指针仍递归展开、squash 自身语义保留；实现中 squash 分支对嵌入指针安全解引用（nil 跳过），容器走 `case reflect.Struct`（squash=true 跳过叶值保护）递归解码后按 squash 语义合并，容器内 `Ptr *Inner` 命中 `case reflect.Ptr` 展开。**与文档一致**。

## 5. 反向 map→struct 解码规则未变

- `git diff -- mapstructure.go` 仅触及 `decodeMapFromStruct`（struct→map 路径）与新增 `structHasMapstructureTags`；`decodeStructFromMap`、`decodePtr` 均不在 diff 中。
- 回归用例 `TestDecode_TaggedStructPointer_FromMapToStruct_Unchanged` 显式验证 map→struct 反向行为不变并通过。

## 6. 快照绑定

- baseline_snapshot：`c110392de269e029ebbc695f9a9c55b4da52d993150bffa2a40336d3948be226`
- source_snapshot：`a19e775e24bc51e60d733e6c7cb384a36a56362f9efeea324104fde54269bc5e`
- test_snapshot：`fecf4f9d7e49c63b481f8904f9da72845550b2d67ff213342f6175ae0f9a3224`
- review_snapshot：`db2efca172e62ffdfaf25a9ab19647ff68ef4fb1a26296f885ae688736905593`
- 快照重算时间：2026-12-05T16:07:10Z

## 7. 结论

rule_review：**passed**。公开说明改动仅限 `README.md` 与 `mapstructure.go` 公开文档注释，只更新说明、未新增功能；未引入新依赖；未改变反向 map→struct 解码规则；示例正确展示了带 `mapstructure` 标签的非 nil 指针展开为嵌套 Map（键由内部标签决定），并区分了 nil 指针、无标签叶结构与时间类型等叶值（保持原样、不被递归展开）。
