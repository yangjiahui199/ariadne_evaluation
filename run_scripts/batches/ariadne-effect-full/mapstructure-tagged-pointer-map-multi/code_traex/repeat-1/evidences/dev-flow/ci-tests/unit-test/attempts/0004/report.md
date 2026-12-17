# unit_test — 叶值保留与 nil 边界轮次（attempt 0004）

- 时间：2026-11-27T20:39:00Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.009s` |
| `go test -count=1 -cover ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.012s  coverage: 89.5% of statements` |
| `go test -count=1 -run 'TestDecode_TaggedPointer' -v ./...` | 0 | 9/9 PASS |

## 覆盖率

- statement 覆盖率实测 89.5%（`go test -count=1 -cover ./...`）。
- 任务未规定覆盖率阈值，仅如实记录，不声称达标某阈值。
- 原始覆盖率 profile 保存在 `unit-test/attempts/0004/coverage.out`。

## 用例核对

本轮新增（task#4，全部真实执行并通过）：

- `TestDecode_TaggedPointerStructToMap_LeafValues`：使用 `LeafValueConfig` 覆盖
  - `*time.Time`（`When`）保持原指针不被展开；
  - `*int`（`Count`）、`*string`（`Name`）标量指针保持原指针；
  - `*UntaggedSubConfig`（`Untagged`）无配置标签叶结构指针保持原值；
  - nil 指针（`NilTagged *TaggedSubConfig`、`NilUntagged *UntaggedSubConfig`、`NilScalar *int`）保持 nil 且解码不 panic。

既有用例（task#2/task#3，继续通过，8/8）：

- `TestDecode_TaggedPointerStructToMap` / `_Nested` / `_NonRecursive` / `_RoundTrip`；
- `TestDecode_TaggedPointerSquash_ValueEmbedded` / `_PointerEmbedded`；
- `TestDecode_TaggedPointerStructToMap_CustomTagName` / `TestDecode_TaggedPointerSquash_CustomTagName`。

## 完整性

- 全量测试 `go test -count=1 ./...` 退出码 0，无跳过、无失败；原有 map→struct 反向解码测试继续通过。
- 未删除失败用例、未降低断言、未缩小统计 scope。

## 结论

UT 真实执行且通过，退出码 0，实测 statement 覆盖率 89.5%；叶值保留（时间/标量/无标签叶结构）与 nil 不 panic 边界均已覆盖；unit_test 门禁 passed。
