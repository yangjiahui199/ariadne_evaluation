# unit_test — 复核累计交付轮次（attempt 0008）

- 时间：2026-11-27T21:46:59Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.010s` |
| `go test -count=1 -cover ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.016s  coverage: 89.5% of statements` |
| `go test -count=1 -run 'TestDecode_TaggedPointerStructToMap_Regression' -v ./...` | 0 | 5/5 子测试 PASS |
| `go test -count=1 -v ./...` | 0 | 143 PASS / 0 FAIL / 0 SKIP |

## 覆盖率

- statement 覆盖率实测 89.5%（`go test -count=1 -cover ./...`，`go tool cover -func` 复核 total 89.5%）。
- 任务未规定覆盖率阈值，仅如实记录，不声称达标某阈值。
- 原始覆盖率 profile 保存在 `unit-test/attempts/0008/coverage.out`。

## 用例核对

本轮（task#8）为复核累计交付，未新增/删除/修改任何测试文件（test_snapshot 与 task#7 通过记录一致：`67d3321f…`），`go test -count=1 ./...` 真实执行且退出码 0。

既有回归与验收用例全部继续通过（不跳过、不删除、不放松断言）：

- `TestDecode_TaggedPointerStructToMap_Regression`：NestedTags / SquashValueEmbedded / SquashPointerEmbedded / ExplicitTagName / NilAndTimeLeafValues（task#6 自动化回归）。
- `TestDecode_TaggedPointerStructToMap` / `_Nested` / `_NonRecursive` / `_RoundTrip`（task#2）。
- `TestDecode_TaggedPointerSquash_ValueEmbedded` / `_PointerEmbedded` / `_CustomTagName`（task#3 squash + 自定义 TagName）。
- `TestDecode_TaggedPointerStructToMap_CustomTagName`（task#3 自定义 TagName）。
- `TestDecode_TaggedPointerStructToMap_LeafValues`（task#4 叶值/nil 边界）。
- `TestDecode_TaggedPointerStructToMap_Combined`（task#5 组合验收）。

## 完整性

- 全量测试 `go test -count=1 ./...` 退出码 0，143 PASS / 0 FAIL / 0 SKIP；原有 map→struct 反向解码测试继续通过。
- 本轮未删除失败用例、未降低断言、未缩小统计 scope、未使用真实外部服务。

## 结论

UT 真实执行且通过，退出码 0，实测 statement 覆盖率 89.5%；累计交付的实现、边界、回归测试与说明经全量测试复核一致，无缺陷；unit_test 门禁 passed。
