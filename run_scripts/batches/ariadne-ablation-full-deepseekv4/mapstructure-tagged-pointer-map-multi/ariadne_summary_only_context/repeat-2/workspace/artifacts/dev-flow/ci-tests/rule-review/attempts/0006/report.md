# rule_review 报告（attempt 0006）

- 阶段: rule_review
- 状态: failed
- source_snapshot: `5d1fb5ab7c3dc4975cd4775e6d70a12486a093f5ed42c4772a24ee9c782dd351`
- test_snapshot: `b287cad00ee75f4a85f76ffd2f5ebfbd6f915ee67b42bf794f841840bfea9338`
- review_snapshot: `3b7cfd132aa68778b843ebf2717dac76588c28e17f5391c5cc15a4ce89613f4d`
- baseline_snapshot: `a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`

## 1. 改动范围（通过）

`git diff --name-only` 仅含两个允许文件：`README.md`、`mapstructure.go`。`go.mod` 未改动、未引入新依赖；无 `_test.go`、无其他禁止文件（`decode_hooks.go`、`error.go`、`CHANGELOG.md`、`LICENSE` 等）改动。满足 docs-only 约束（允许文件 README.md / mapstructure.go）。

## 2. 仅文档/注释改动（通过）

diff 仅新增 README.md 的「Decoding Structs to Maps」小节与 mapstructure.go 的 package 文档注释，均为纯文档/注释文本，无代码逻辑行改动、无测试文件改动。经逐行核对 diff，无任何 `func`/语句/表达式等可执行代码变更。

## 3. 文档准确性核验（失败）

对照当前实际实现 `mapstructure.go` 的 `decodeMapFromStruct`（行 948-1048，原始 4 参版本，无 `expandPtrStruct`/`isLeafStruct`），并用临时测试实际执行验证（执行后已删除临时测试文件，未改变工作区），发现文档描述与代码实际行为多处矛盾：

| 文档声称 | 实际行为（实测） | 结论 |
| --- | --- | --- |
| 带 tag 的非 nil `*Child`（如 `Kid *Child \`mapstructure:"kid"\``）展开为嵌套 map，`out["kid"]` 为 `map[string]interface{}` | `out["kid"]` = `*mapstructure.Child` 裸指针（`switch v.Kind()` 无 `reflect.Ptr` 分支，落入 `default` 直接写入指针） | 矛盾 |
| `time.Time` 值字段保留为 `time.Time`，不展开为空 map | `out["When"]` = 空 `map[string]interface{}`（`case reflect.Struct` 递归展开，time.Time 无导出字段 → 空 map） | 矛盾 |
| `*time.Time` 指针字段保留为 `*time.Time` | 保留为 `*time.Time` 裸指针（default 分支） | 一致 |
| 无导出字段的 opaque/标量式结构体作为叶值保留 | `out["O"]` = 空 `map[string]interface{}`（`case reflect.Struct` 递归展开） | 矛盾 |
| `*string`/`*int` 等标量指针保留原始指针 | 保留原始指针（default 分支） | 一致 |
| nil 指针无 omitempty 时键存在值为 nil | 键存在值为 nil（default 分支） | 一致 |
| 被 `,squash` 展平的 nil 嵌入指针「安全跳过」 | 返回错误 `cannot squash non-struct type '*...'`（行 985-986 `v.Elem()` 对 nil 返回 Invalid 值，`v.Kind() != reflect.Struct` 触发报错，而非「安全跳过」） | 矛盾 |

根因：文档描述的 struct→map 容器指针展开与叶值保留行为（req-1/req-3/req-4 的核心实现）在当前代码中并不存在。`decodeMapFromStruct` 仍是原始 4 参版本：指针字段（含 `*Child`）走 `switch` 的 `default` 分支原样写入裸指针；结构体字段（含 `time.Time`、opaque 结构体）走 `case reflect.Struct` 被递归展开为空 map；nil squash 嵌入指针返回错误而非「安全跳过」。同时 `mapstructure_test.go` 中不存在任何 `TestDecode_StructToMap_*` 回归用例（grep 计数为 0）。

## 结论

本地规则 review 存在违规：README.md / mapstructure.go 公开注释描述的行为与当前代码实现相矛盾，违反 req-6「文档须准确描述已实现的 struct→map 行为、不引入与实现矛盾的表述」（对应 acc-21 示例输出、acc-22 nil squash、acc-23 opaque 叶结构、acc-24 时间叶值、acc-25 兼容性）。根因是文档所描述的实现（todo-1）在当前代码中缺失，属于实现缺口而非单纯的文档措辞问题。rule_review 判为 **failed**。
