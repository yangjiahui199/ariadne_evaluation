# Unit Test — attempt 0007

- plan_id: rp-mapstructure-tagged-pointer-map
- generated_at: 2026-11-27T22:24:43Z
- source_snapshot: b60fbd5fd650b79c950e82493533da1122e9ce6226ae85337c6c996274a3cf39
- test_snapshot: a8c5184e61612d8513d7b783363e41d723818715040a32d6cf405b5c8d1a62aa

## 结论

passed。`go test -count=1 ./...` 退出码 0，覆盖率 89.5% statements（无阈值要求，如实记录），go vet ./... 退出码 0。

## 命令与退出码

| 命令 | 退出码 |
| --- | --- |
| go test -count=1 ./... | 0 |
| go test -count=1 -coverprofile=.../coverage.out ./... | 0 |
| go vet ./... | 0 |

## 结果

- `ok github.com/mitchellh/mapstructure`
- 覆盖 89.5% of statements
- 新增 struct→map 回归用例可被 go test 发现：TestDecode_TaggedPointer_FromStructToMap、TestDecode_TaggedPointerDeep_FromStructToMap、TestDecode_TaggedPointerNil_FromStructToMap、TestDecode_TaggedPointerSquash_FromStructToMap、TestDecode_TaggedPointerCustomTagName_FromStructToMap、TestDecode_LeafValues_FromStructToMap、TestDecode_NilEmbeddedPointerSquash_FromStructToMap、TestDecode_FromStructToMap_Regression。
- go test -v 输出 `--- FAIL` 计数为 0，全部 PASS，既有 map→struct 测试无回归。
