# unit_test — 自动化回归轮次（attempt 0006）

- 时间：2026-11-27T21:12:30Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.014s` |
| `go test -count=1 -cover ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.015s  coverage: 89.5% of statements` |
| `go test -count=1 -run 'TestDecode_TaggedPointerStructToMap_Regression' -v ./...` | 0 | 5/5 子测试 PASS |

## 覆盖率

- statement 覆盖率实测 89.5%（`go test -count=1 -cover ./...`）。
- 任务未规定覆盖率阈值，仅如实记录，不声称达标某阈值。
- 原始覆盖率 profile 保存在 `unit-test/attempts/0006/coverage.out`。

## 用例核对

本轮新增（task#6，自动化回归 AC-014 / AC-015 / REQ-IMPL-011 / REQ-POLICY-012，真实执行并通过）：

- `TestDecode_TaggedPointerStructToMap_Regression`，通过子测试在单一可发现的回归中覆盖四类场景：
  - `NestedTags`：含标签结构体指针递归成嵌套 map、内部标签决定键名；
  - `SquashValueEmbedded` / `SquashPointerEmbedded`：值嵌入 / 指针嵌入的 `,squash` 展平容器内带标签指针递归，展平键并入外层 map；
  - `ExplicitTagName`：自定义 `json` TagName 下的递归判定与键名读取；
  - `NilAndTimeLeafValues`：`*time.Time` 与 `*int` 保持原值不展平；含标签 / 无标签 / 标量 nil 指针均保持 nil 且解码不 panic。

既有用例（task#2..task#5，继续通过，不跳过不删除）：

- `TestDecode_TaggedPointerStructToMap` / `_Nested` / `_NonRecursive` / `_RoundTrip`；
- `TestDecode_TaggedPointerSquash_ValueEmbedded` / `_PointerEmbedded`；
- `TestDecode_TaggedPointerStructToMap_CustomTagName` / `TestDecode_TaggedPointerSquash_CustomTagName`；
- `TestDecode_TaggedPointerStructToMap_LeafValues`；
- `TestDecode_TaggedPointerStructToMap_Combined`（task#5 组合验收）。

## 完整性

- 全量测试 `go test -count=1 ./...` 退出码 0，无跳过、无失败；原有 map→struct 反向解码测试继续通过。
- 未删除失败用例、未降低断言、未缩小统计 scope、未使用真实外部服务。

## 结论

UT 真实执行且通过，退出码 0，实测 statement 覆盖率 89.5%；自动化回归 `TestDecode_TaggedPointerStructToMap_Regression` 的五个子测试覆盖嵌套标签 / squash（值 + 指针嵌入）/ 显式 TagName / nil 与时间叶值四类场景并全部 PASS；unit_test 门禁 passed。
