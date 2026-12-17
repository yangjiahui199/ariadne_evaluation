# unit_test 报告（attempt 0005）

- 阶段: unit_test
- 状态: passed
- source_snapshot: `552b38b12edcbcd7e9c88629f4b7923d382e6381af8cc385fb68d36263d2ce91`
- test_snapshot: `439afe82412295f82aa793d1d002c0ccc466dd43f0ada4a6d99e8d913e4f713f`

## 命令与结果

```text
$ go test -count=1 ./...
ok  	github.com/mitchellh/mapstructure	0.011s
```

- 命令文本: `go test -count=1 ./...`
- 退出码: `0`
- 运行结果: `ok  github.com/mitchellh/mapstructure  0.011s`

## 新增回归可被发现并实际运行

`go test -count=1 -run 'TestDecode_StructToMap' -v ./...` 实际执行到全部 16 个新增用例并全部 PASS：

- TestDecode_StructToMap_NamedPointerToStructExpanded
- TestDecode_StructToMap_TaggedPointerToStructExpanded
- TestDecode_StructToMap_RecursivePointerToStructExpanded
- TestDecode_StructToMap_NilPointerToStruct
- TestDecode_StructToMap_NonStructPointerUnchanged
- TestDecode_StructToMap_InnerTaggedFieldsUseInnerTagKeys
- TestDecode_StructToMap_SquashedEmbeddedTaggedPointerExpanded
- TestDecode_StructToMap_SquashedEmbeddedPointerStructTaggedPointerExpanded
- TestDecode_StructToMap_CustomTagName
- TestDecode_StructToMap_CustomTagNameOptions
- TestDecode_StructToMap_DefaultTagNameUnchanged
- TestDecode_StructToMap_SquashCustomTagTaggedPointer
- TestDecode_StructToMap_TimeTypesAreLeafValues
- TestDecode_StructToMap_ScalarPointersAreLeafValues
- TestDecode_StructToMap_OpaqueLeafStructPreserved
- TestDecode_StructToMap_NilPointersDoNotPanic

全量 `go test -count=1 ./...`（不指定 `-run` 过滤）退出码 0，既有用例与新增用例全部执行通过。

## 覆盖率

- 口径: statement，`go test -cover ./...`
- 实测: `89.4% of statements`
- 阈值: 无（任务未给定，按实测报告）

## 结论

本地 UT 真实执行通过，退出码 0；新增回归可被发现并实际运行；命令文本、退出码与运行结果已保存。
