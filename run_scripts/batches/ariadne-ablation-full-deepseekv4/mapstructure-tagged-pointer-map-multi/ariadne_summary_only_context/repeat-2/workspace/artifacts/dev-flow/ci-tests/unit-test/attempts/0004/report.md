# 单元测试报告（unit_test / attempt 0004）

## 结论

**passed** — `go test -count=1 ./...` 退出码 0，全量测试通过（143 个用例/示例，0 FAIL）。

## 命令与结果

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/mitchellh/mapstructure 0.010s` |
| `go test -count=1 -v ./...`（补充，用于逐用例证据） | 0 | 全部 PASS，`ok  github.com/mitchellh/mapstructure 0.011s` |

命令文本、退出码与原始输出见 `test-output.txt`。

## 本次覆盖的 struct→map 关键用例（全部 PASS）

指针展开 / 标签 / squash / TagName：

- `TestDecode_StructToMap_NamedPointerToStructExpanded`
- `TestDecode_StructToMap_TaggedPointerToStructExpanded`
- `TestDecode_StructToMap_RecursivePointerToStructExpanded`
- `TestDecode_StructToMap_InnerTaggedFieldsUseInnerTagKeys`
- `TestDecode_StructToMap_SquashedEmbeddedTaggedPointerExpanded`
- `TestDecode_StructToMap_SquashedEmbeddedPointerStructTaggedPointerExpanded`
- `TestDecode_StructToMap_CustomTagName`
- `TestDecode_StructToMap_CustomTagNameOptions`
- `TestDecode_StructToMap_DefaultTagNameUnchanged`
- `TestDecode_StructToMap_SquashCustomTagTaggedPointer`

叶值保留 / nil 指针不 panic：

- `TestDecode_StructToMap_TimeTypesAreLeafValues`
- `TestDecode_StructToMap_ScalarPointersAreLeafValues`
- `TestDecode_StructToMap_OpaqueLeafStructPreserved`
- `TestDecode_StructToMap_NilPointerToStruct`
- `TestDecode_StructToMap_NonStructPointerUnchanged`
- `TestDecode_StructToMap_NilPointersDoNotPanic`

既有测试 `TestDecode_StructTaggedWithOmitempty_KeepNonEmptyValues`（期望值改为展开后的嵌套 map）同样通过；正向 map→struct 相关既有用例（`TestDecode_mapToStruct`、`TestMap`、`TestBasic_Struct` 等）均通过，行为保持不变。

## 说明

本轮仅执行 review 与单元测试；未执行 compile / deploy / functional_test / AB / CD。
