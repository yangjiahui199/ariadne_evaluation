# unit_test 0006 — REQ-14 复核累计交付

- generated_at: 2026-11-27T22:08:40Z
- plan_id: rp-mapstructure-tagged-pointer-map
- source_snapshot: b60fbd5fd650b79c950e82493533da1122e9ce6226ae85337c6c996274a3cf39
- test_snapshot: a8c5184e61612d8513d7b783363e41d723818715040a32d6cf405b5c8d1a62aa
- review_snapshot: 8991094fe6e36f754030d870c71f87c846983fc0e0f827e9c7213c2a2c07d49b
- 结论: passed

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok github.com/mitchellh/mapstructure` |
| `go test -count=1 -coverprofile=... ./...` | 0 | `coverage: 89.5% of statements` |
| `go test -count=1 -list '...' ./...` | 0 | 可见 8 个回归/专项用例 |
| `go vet ./...` | 0 | 无输出 |

## 测试结果

- 全部测试通过：`--- FAIL` 数量 0，`--- PASS` 数量 139。
- 回归用例 TestDecode_FromStructToMap_Regression 四个子场景全部 PASS：
  - nested-tags（单层 TaggedPointer 与多层 TaggedPointerDeep 递归展开为嵌套 map、内部标签决定键）
  - squash（TaggedPointerSquash 容器字段展平到外层、带标签指针展开为嵌套 map）
  - explicit-tagname（自定义 TagName='other' 生效）
  - nil-and-time-leaves（time.Time/*time.Time/*string/*int/无标签 *Basic 保持叶值、nil 标签指针不展开、nil squash 嵌入指针不 panic）
- 7 个专项用例（TestDecode_TaggedPointer_FromStructToMap、TestDecode_TaggedPointerDeep_FromStructToMap、TestDecode_TaggedPointerNil_FromStructToMap、TestDecode_TaggedPointerSquash_FromStructToMap、TestDecode_TaggedPointerCustomTagName_FromStructToMap、TestDecode_LeafValues_FromStructToMap、TestDecode_NilEmbeddedPointerSquash_FromStructToMap）全部 PASS。
- 既有 map→struct 反向解码、squash、嵌入指针、嵌套结构体等测试无回归。

## 覆盖率

- 89.5% statements（任务未给定阈值，如实记录；scope 为整个包，口径按 go cover statements）。

## 结论

通过。`go test -count=1 ./...` 退出码 0，回归测试可发现、可运行且全绿，既有用例无回归，`go vet` 退出码 0。命令、退出码与结果均已保存。
