# rule_review 报告（attempt 0005）

基线：git HEAD `38f3a777d1f8ee782e4f3583233a02c75bced722`（"Benchmark baseline"，原始未修改上游）。

本轮为「累计交付一致性复核」：对当前候选上已完成的 `Decode from struct to map` 改动、
边界处理、回归测试与用户可见说明逐项交叉核验，不制造新功能或改动。

## 1. 变更范围（与允许范围一致）

`git diff --name-only HEAD`：仅 `mapstructure.go`、`mapstructure_test.go`、`README.md` 三文件；
`git diff --numstat HEAD` = `mapstructure.go 30 0`、`mapstructure_test.go 494 0`、`README.md 54 0`，均为纯新增（0 删除）。
`git diff -- go.mod` 为空，仓库无 go.sum，无新增依赖。未触碰任何其他源码文件（decode_hooks.go、error.go 等）。

## 2. 逐项一致性核验（实现 ↔ 测试 ↔ 说明 ↔ 验收边界）

| 验收边界 | 实现（mapstructure.go） | 回归测试（mapstructure_test.go） | 说明（README.md） | 结论 |
| --- | --- | --- | --- | --- |
| 带配置标签 TagName（空回退 mapstructure）的非 nil 结构体指针递归转 Map | `decodeMapFromStruct` 内解引用块（约 949-953 行）+ `structHasConfigTags`（约 1003-1019 行）；`NewDecoder` 空 TagName 回退 `mapstructure`（380-382 行） | `TestDecode_TaggedStructPointer_FromStructToMap`、`…_CustomTagName_…`、`…_EmptyTagNameFallsBackToDefault_…`、`…_DefaultTagNotTriggeredWithCustomTagName_…` | 「Struct to Map」章节：非 nil 带标签指针递归成嵌套 Map；TagName 空回退 mapstructure、自定义替换默认 | 一致 |
| squash 展平容器内带标签指针同样递归 | squash 解引用发生在字段循环内，随后同一解引用块作用于展平容器的子字段 | `TestDecode_SquashedContainer_TaggedStructPointer_FromStructToMap`、`TestDecode_SquashedPointerContainer_TaggedStructPointer_FromStructToMap`、`TestDecode_SquashedContainer_PointerBoundaries_FromStructToMap` | 「,squash（或 Squash 配置）容器内标签指针仍按上述规则展开」 | 一致 |
| 不展开时间类型/标量指针/无对应标签的叶结构 | 条件 `v.Elem().Kind()==Struct && structHasConfigTags(...)`；time.Time/无标签结构无标签→false；`*int` 非 struct→false | `TestDecode_TimeAndLeafValuePreservation_FromStructToMap`（*time.Time / *int / 无标签 *struct 均保持原指针） | 「叶子值永不展开：无标签结构指针、`*int`、`*time.Time` 保持原指针」 | 一致 |
| nil 指针不 panic | 解引用块含 `!v.IsNil()` 守卫 | `TestDecode_TaggedStructPointer_NilFromStructToMap`、`TestDecode_NilPointers_NoPanic_FromStructToMap` | 「nil 指针保持 nil 且不 panic」 | 一致 |
| map→struct 反向解码行为不变 | 改动仅在 struct→map 方向 `decodeMapFromStruct` 及新增辅助函数；`decodeStructFromMap` 未出现在 diff 中 | 既有 map→struct 用例（`TestDecode_EmbeddedSquash`、`TestDecode_EmbeddedPointerSquash_FromMapToStruct`、`TestNestedType` 等）仍通过 | 未涉及反向行为变更 | 一致 |

## 3. 测试完整性核验

- 仅追加、未修改/删除既有用例（三文件 0 删除行）；新增测试仅追加 import `time`（标准库）。
- 无 `t.Skip`/`Skip(`，未跳过旧用例、未放松断言。
- 未使用真实外部服务：新增用例全部为内存结构体与固定 `time.Date(2026,12,5,...)`。

## 4. 结论

实现、边界处理、回归测试与用户可见说明彼此一致，且与既有验收边界逐项吻合，未发现缺陷。
本轮未修改任何代码、测试或说明文件。
