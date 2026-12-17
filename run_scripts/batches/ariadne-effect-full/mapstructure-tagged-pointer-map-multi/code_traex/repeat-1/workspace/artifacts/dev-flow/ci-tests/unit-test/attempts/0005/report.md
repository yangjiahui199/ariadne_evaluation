# unit_test — 组合验收信息轮次（attempt 0005）

- 时间：2026-11-27T20:54:46Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.009s` |
| `go test -count=1 -cover ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.010s  coverage: 89.5% of statements` |
| `go test -count=1 -run 'TestDecode_TaggedPointer' -v .` | 0 | 10/10 PASS |

## 覆盖率

- statement 覆盖率实测 89.5%（`go test -count=1 -cover ./...`）。
- 任务未规定覆盖率阈值，仅如实记录，不声称达标某阈值。
- 原始覆盖率 profile 保存在 `unit-test/attempts/0005/coverage.out`。

## 用例核对

本轮新增（task#5，组合验收场景 AC-013 / REQ-ACCEPT-011，真实执行并通过）：

- `TestDecode_TaggedPointerStructToMap_Combined`：使用单个 `CombinedConfig` 结构（json TagName）同时包含
  - `CombinedConfigSquash`（`json:",squash"`）被 `,squash` 展平的容器，其内 `Sub *CombinedConfigInner` 键 `sub` 并入外层 map；
  - 带自定义标签（json）的内部配置对象 `CombinedConfigInner` 按 json TagName 递归成嵌套 map；
  - 不应递归展平的时间指针 `*time.Time` 与标量指针 `*int` 保持原值不被展开；
  - 断言三类元素互不干扰。

既有用例（task#2/task#3/task#4，继续通过，9/9）：

- `TestDecode_TaggedPointerStructToMap` / `_Nested` / `_NonRecursive` / `_RoundTrip`；
- `TestDecode_TaggedPointerSquash_ValueEmbedded` / `_PointerEmbedded`；
- `TestDecode_TaggedPointerStructToMap_CustomTagName` / `TestDecode_TaggedPointerSquash_CustomTagName`；
- `TestDecode_TaggedPointerStructToMap_LeafValues`。

## 完整性

- 全量测试 `go test -count=1 ./...` 退出码 0，无跳过、无失败；原有 map→struct 反向解码测试继续通过。
- 未删除失败用例、未降低断言、未缩小统计 scope。

## 结论

UT 真实执行且通过，退出码 0，实测 statement 覆盖率 89.5%；组合验收场景（squash 展平容器 + 自定义标签内部配置对象 + 时间/标量指针不展平）已由 `TestDecode_TaggedPointerStructToMap_Combined` 覆盖并通过；unit_test 门禁 passed。
