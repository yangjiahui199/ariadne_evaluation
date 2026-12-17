# unit_test — squash 与自定义标签验证轮次（attempt 0003）

- 时间：2026-11-27T20:24:02Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 命令与退出码

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.010s` |
| `go test -count=1 -cover ./...` | 0 | `ok  github.com/mitchellh/mapstructure  0.012s  coverage: 89.5% of statements` |
| `go test -count=1 -run 'TestDecode_TaggedPointer' -v ./...` | 0 | 8/8 PASS |

## 覆盖率

- statement 覆盖率实测 89.5%（`go test -count=1 -cover ./...`）。
- 任务未规定覆盖率阈值，仅如实记录，不声称达标某阈值。
- 原始覆盖率 profile 保存在 `unit-test/attempts/0003/coverage.out`。

## 用例核对（本轮新增 task#3 用例 + task#2 既有用例）

task#3 新增 4 个测试（全部真实执行并通过）：

- `TestDecode_TaggedPointerSquash_ValueEmbedded`：`SquashTaggedInner` 值嵌入、`,squash` 展平，`Sub *TaggedSubConfig` 递归为嵌套 map，键并入外层 map（`sub`/`title`）。
- `TestDecode_TaggedPointerSquash_PointerEmbedded`：`*SquashTaggedInner` 指针嵌入、`,squash` 展平，同样递归并并入外层 map。
- `TestDecode_TaggedPointerStructToMap_CustomTagName`：`DecoderConfig.TagName="json"` 下指针递归判定与键名按 `json` 标签读取。
- `TestDecode_TaggedPointerSquash_CustomTagName`：`TagName="json"` 下 `json:",squash"` 展平与内部键名均按 json 标签。

task#2 既有 4 个用例继续通过：

- `TestDecode_TaggedPointerStructToMap` / `_Nested` / `_NonRecursive` / `_RoundTrip`。

## 完整性

- 全量测试 `go test -count=1 ./...` 退出码 0，无跳过、无失败。
- 未删除失败用例、未降低断言、未缩小统计 scope。

## 结论

UT 真实执行且通过，退出码 0，实测 statement 覆盖率 89.5%；squash 值嵌入/指针嵌入与自定义 TagName 场景均已覆盖；unit_test 门禁 passed。
