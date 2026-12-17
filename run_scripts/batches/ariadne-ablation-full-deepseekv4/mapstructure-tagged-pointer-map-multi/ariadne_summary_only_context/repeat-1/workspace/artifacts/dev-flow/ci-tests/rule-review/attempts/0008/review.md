# rule_review（attempt 0008）

## 结论

**passed**：本轮候选的完整业务差异（`mapstructure.go`、`mapstructure_test.go`、`README.md`）对照原始基线（git HEAD `7fc62358`）真实检查，无阻塞违规、无越界改动、无新依赖；实现、边界处理、回归测试与文档说明四者一致。

## 对照基线

- baseline（source scope，git HEAD）：`fa6d62ac9173622b3955eb5e1ae0b6a57efd69802a32b4e8c095b928413f80e3`（`mapstructure.go`/`decode_hooks.go`/`error.go`/`go.mod` 原始版本，`entry_count=4`）
- 当前 source scope：`06133c79a678b4367b87c49c1cfe8cc3efc0761483eb812e7a8c069563b344de`（`entry_count=4`）
- 当前 test scope：`22fa788a349dee2d7400d493db101bd405003a5799766d11fcc35922c801bbec`（`entry_count=5`）
- 当前 review scope（`.` 排除 `artifacts`）：`ddc712c61746a13bc1910cf4be5e280d233ce5532ca157ba6520efb07c72aaba`（`entry_count=82`，含业务源码/测试与 dev-flow 配置，无意外业务文件）

## 允许范围核对

`git status --porcelain` 与 `git diff` 显示仅以下文件被修改（均为 `constraints.allowed_business_paths` 内）：

| 文件 | 状态 | 说明 |
| --- | --- | --- |
| `mapstructure.go` | modified (+32) | 仅 `decodeMapFromStruct` 的 struct→map 路径新增 reflect.Ptr 解引用块，以及只读辅助函数 `structHasTaggedField` |
| `mapstructure_test.go` | modified (+290) | 补回 8 个带标签指针回归测试与辅助类型，标准 Go 测试 |
| `README.md` | modified (+82) | 补充 `Decoding Structs to Maps` 说明与示例 |

`go.mod` 未变（`d12bdf09...` 与基线一致），无新依赖。`decode_hooks.go`、`decode_hooks_test.go`、`error.go`、`mapstructure_bugs_test.go`、`mapstructure_benchmark_test.go`、`mapstructure_examples_test.go`、`CHANGELOG.md`、`LICENSE` 等禁止/无关文件均未改动。

## 实现核对（mapstructure.go）

- 新增解引用块位于 `decodeMapFromStruct` 的 tag 解析之后、`switch v.Kind()` 之前（约 943-952 行）：
  ```go
  if v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct &&
      structHasTaggedField(v.Elem().Type(), d.config.TagName) {
      v = v.Elem()
  }
  ```
- 三重守卫正确：非 nil（`!v.IsNil()`）、指向 struct（`v.Elem().Kind() == reflect.Struct`）、指向 struct 内存在带配置标签的导出字段（`structHasTaggedField(v.Elem().Type(), d.config.TagName)`）。解引用后落入既有 `reflect.Struct` 分支递归构建嵌套 map，键由内部字段配置标签决定，支持多层嵌套。
- `structHasTaggedField` 只读、不修改状态；跳过未导出字段（`f.PkgPath != ""`），标签名取自 `d.config.TagName`，不写死默认标签。
- nil 指针、无标签结构体指针、时间类型/标量指针均不满足解引用条件，落入 `default` 分支按原指针值写入，不展开、不 panic。
- `decodeStructFromMap`（map→struct 反向解码）及其它函数未改动，符合 `reverse_decode_unchanged`。

## 测试核对（mapstructure_test.go）

补回 8 个标准 Go 测试，无 build tag 隔离、无 `t.Skip`、无真实外部服务：

1. `TestDecode_TaggedPointerStructToMap` — 非 nil 带标签指针递归展开为嵌套 map，键由内部标签决定（A1）
2. `TestDecode_TaggedPointerStructToMap_MultiLevel` — 多层嵌套递归展开（A2）
3. `TestDecode_TaggedPointerStructToMap_NilAndUntagged` — nil 指针与无标签指针保持原行为（A3/A4）
4. `TestDecode_TaggedPointerSquash_StructToMap` — `,squash` 容器内带标签指针展开并展平（A9）
5. `TestDecode_TaggedPointerStructToMap_CustomTagName` — 自定义 `TagName` 遵循 `d.config.TagName`（A10）
6. `TestDecode_NilPointerInSquashContainer` — squash 容器内 nil 指针不 panic（A15）
7. `TestDecode_TimePointerPreserved` — `*time.Time` 保留原指针（A12）
8. `TestDecode_ScalarPointersPreserved` — `*int`/`*string`/`*bool` 保留原指针（A13）

既有旧用例全部保留、未跳过/删除/规避、断言未放宽（`no_skip_existing_cases`/`no_relax_existing_assertions` 满足）。

## 文档核对（README.md）

- 新增 `Decoding Structs to Maps` 段落，与恢复后的 `decodeMapFromStruct` 行为一致。
- 含带 `mapstructure` 标签的非 nil 指针解码为嵌套 map 的完整示例（类型定义 + 输入 + 输出），输出键为内部字段标签名（A20）。
- 明确区分三类情况：nil 指针（原样 nil、不 panic）、无相应标签字段（原样指针值）、时间等叶类型字段（保留原指针/值），并说明 `TagName` 与 `,squash` 语义（A21）。
- 文档未声称实现之外的行为；与测试覆盖的行为一致。

## 非阻塞观察

README 示例输出中 `"note": note` 与 `"when": &now` 的注释语义正确（`Note`/`When` 为 `*string`/`*time.Time`，实际结果保留指针），注释与正文 bullet 无矛盾，不构成门禁缺陷，本轮不改动受评源码/测试/文档，保持原样。

## checks

| check | 结果 |
| --- | --- |
| 仅允许文件被修改 | passed |
| 无新依赖（go.mod 不变） | passed |
| 改动限于 decodeMapFromStruct struct→map 路径 | passed |
| map→struct 反向解码不变 | passed |
| 回归测试标准可发现、无 skip、无外部服务 | passed |
| 文档与实现一致 | passed |
