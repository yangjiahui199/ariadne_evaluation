# unit_test — 文档更新轮次（attempt 0007）

- 时间：2026-11-27T21:29:10Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.010s` |
| `go test -count=1 -cover ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.012s  coverage: 89.5% of statements` |
| `go test -count=1 -run 'TestDecode_TaggedPointerStructToMap_Regression' -v ./...` | 0 | 5/5 子测试 PASS |

## 覆盖率

- statement 覆盖率实测 89.5%（`go test -count=1 -cover ./...`）。
- 任务未规定覆盖率阈值，仅如实记录，不声称达标某阈值。
- 原始覆盖率 profile 保存在 `unit-test/attempts/0007/coverage.out`。

## 用例核对

本轮（task#7）为文档更新，不新增/删除/修改测试文件（test_snapshot 与上轮通过记录一致：`67d3321f…`），`go test -count=1 ./...` 真实执行且退出码 0。

既有回归与验收用例全部继续通过（不跳过、不删除）：

- `TestDecode_TaggedPointerStructToMap_Regression`：NestedTags / SquashValueEmbedded / SquashPointerEmbedded / ExplicitTagName / NilAndTimeLeafValues（task#6 自动化回归）。
- `TestDecode_TaggedPointerStructToMap` / `_Nested` / `_NonRecursive` / `_RoundTrip`（task#2）。
- `TestDecode_TaggedPointerSquash_ValueEmbedded` / `_PointerEmbedded` / `_CustomTagName`（task#3 squash + 自定义 TagName）。
- `TestDecode_TaggedPointerStructToMap_CustomTagName`（task#3 自定义 TagName）。
- `TestDecode_TaggedPointerStructToMap_LeafValues`（task#4 叶值/nil 边界）。
- `TestDecode_TaggedPointerStructToMap_Combined`（task#5 组合验收）。

## 完整性

- 全量测试 `go test -count=1 ./...` 退出码 0，无跳过、无失败；原有 map→struct 反向解码测试继续通过。
- 本轮未删除失败用例、未降低断言、未缩小统计 scope、未使用真实外部服务。

## 结论

UT 真实执行且通过，退出码 0，实测 statement 覆盖率 89.5%；文档更新未影响任何解码行为，全量测试与既有回归/验收用例继续通过；unit_test 门禁 passed。
