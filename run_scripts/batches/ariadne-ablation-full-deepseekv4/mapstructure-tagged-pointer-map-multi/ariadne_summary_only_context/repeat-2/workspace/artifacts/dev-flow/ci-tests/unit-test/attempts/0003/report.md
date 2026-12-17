# 单元测试报告（unit_test / attempt 0003）

## 结论

**passed** — `go test -count=1 ./...` 退出码 0，全量测试通过。

## 命令与结果

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/mitchellh/mapstructure 0.011s` |
| `go test -count=1 -v ./...`（补充，用于逐用例证据） | 0 | 全部 PASS，`ok  github.com/mitchellh/mapstructure 0.014s` |

命令文本、退出码与原始输出见 `test-output.txt`。

## 本次覆盖的 struct→map 指针展开用例（全部 PASS）

- `TestDecode_StructToMap_NamedPointerToStructExpanded`
- `TestDecode_StructToMap_TaggedPointerToStructExpanded`
- `TestDecode_StructToMap_RecursivePointerToStructExpanded`
- `TestDecode_StructToMap_NilPointerToStruct`
- `TestDecode_StructToMap_NonStructPointerUnchanged`
- `TestDecode_StructToMap_InnerTaggedFieldsUseInnerTagKeys`
- `TestDecode_StructToMap_SquashedEmbeddedTaggedPointerExpanded`
- `TestDecode_StructToMap_SquashedEmbeddedPointerStructTaggedPointerExpanded`
- `TestDecode_StructToMap_CustomTagName`
- `TestDecode_StructToMap_CustomTagNameOptions`
- `TestDecode_StructToMap_DefaultTagNameUnchanged`
- `TestDecode_StructToMap_SquashCustomTagTaggedPointer`

既有测试 `TestDecode_StructTaggedWithOmitempty_KeepNonEmptyValues`（期望值改为展开后的嵌套 map）同样通过。

## 说明

本轮仅执行 review 与单元测试；未执行 compile / deploy / functional_test / AB / CD。
