# unit_test 0005 — 全量 UT 结果

- generated_at: 2026-11-27T21:50:08Z
- command: `go test -count=1 ./...`
- exit_code: 0
- 结论: passed

## 结果

```
ok  	github.com/mitchellh/mapstructure	0.011s
```

- 覆盖率: 89.5% statements（任务未规定阈值，如实记录实测口径）。
- `go test -list` 可见回归用例，退出码 0：

```
TestDecode_TaggedPointer_FromStructToMap
TestDecode_TaggedPointerDeep_FromStructToMap
TestDecode_TaggedPointerNil_FromStructToMap
TestDecode_TaggedPointerSquash_FromStructToMap
TestDecode_TaggedPointerCustomTagName_FromStructToMap
TestDecode_LeafValues_FromStructToMap
TestDecode_NilEmbeddedPointerSquash_FromStructToMap
TestDecode_FromStructToMap_Regression
```

- 回归用例 TestDecode_FromStructToMap_Regression 四个子场景全部 PASS：
  - nested-tags / squash / explicit-tagname / nil-and-time-leaves
- `go test -count=1 -v ./...` 中 `--- FAIL` 数量为 0，整体 `PASS`。
- `go vet ./...` 退出码 0。

## 结论

通过。既有 map→struct 测试无回归，新增 struct→map 专项用例与自动化回归全部通过。
