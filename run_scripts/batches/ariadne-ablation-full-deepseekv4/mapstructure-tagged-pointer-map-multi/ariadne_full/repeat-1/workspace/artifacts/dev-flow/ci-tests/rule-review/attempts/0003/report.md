# rule_review 报告（attempt 0003）

基线：git HEAD `38f3a777d1f8ee782e4f3583233a02c75bced722`（"Benchmark baseline"，原始未修改上游）。

本轮对应当前工作区（与 implementation 记录一致），实际快照：
- baseline_snapshot `a66b39f5…`
- source_snapshot `3dc541fd…`（mapstructure.go + decode_hooks.go + error.go + go.mod）
- test_snapshot `a0f33272…`（5 个测试文件）
- review_snapshot `84cd768b…`（业务根，排除 artifacts/.ariadne/.claude/.codex/.trae/.dev_sim_data）

三者与本轮 `dev_sim snapshot` 实时计算结果一致，代码自 implementation 后无变化。

## 1. 变更范围核验（允许文件 / 禁止文件 / 任务规则）

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| 仅允许文件被改动 | PASS | `git status` / `git diff --name-only` 仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` |
| go.mod / go.sum 零差异 | PASS | `git diff -- go.mod go.sum` 为空；仓库不存在 go.sum |
| 无新增依赖 | PASS | go.mod 无变化；新增代码仅使用既有标准库 `reflect`/`strings`；测试新增 import 仅 `time`（标准库），无新第三方依赖 |
| 生产改动仅限 struct→map 路径 | PASS | mapstructure.go 仅两处新增：`decodeMapFromStruct` 内解引用块（943–953 行）+ 新辅助 `structHasConfigTags`（1003–1019 行）；未触碰 `decodeStructFromMap` / `decodeMapFromMap` / `decodePtr` / `decode_hooks.go` / `error.go` |
| 测试仅追加、未修改/删除现有用例 | PASS | `git diff --numstat` 为 `README.md 19 0`、`mapstructure.go 30 0`、`mapstructure_test.go 494 0`，三文件均为 0 删除（`git diff` 中以 `-` 起始的仅 3 处 `--- a/...` 头，无内容删除行） |
| 未跳过旧用例 | PASS | `grep -n "t.Skip\|Skip(" mapstructure_test.go` 无匹配，全文件无任何跳过逻辑 |
| README 仅补充 struct→map 说明 | PASS | 仅新增 "Struct to Map" 一节（19 行），未改动其他内容 |
| 未改变 map→struct 反向解码规则 | PASS | 改动仅在 struct→map 方向（`decodeMapFromStruct` 及其辅助 `structHasConfigTags`）；map→struct 方向的 `decodeStructFromMap`（1268 行起）及 `decodeStructFromMap` 内的 tag 解析未被修改 |
| 未使用真实外部服务 | PASS | 新增测试仅使用内存结构体与 `time.Date`（固定 UTC 时间），无网络/http/io/外部调用 |

## 2. 新增回归覆盖四类场景核验

`go test -count=1 -list '.*' ./...` 与 `go test -count=1 -v -run 'FromStructToMap' ./...` 确认 12 个新用例均被测试框架实际发现并运行（全部 `--- PASS`）。

| 场景 | 覆盖用例 |
| --- | --- |
| 嵌套标签 | `TestDecode_TaggedStructPointer_FromStructToMap`（内层 `Inner` 带 `name`/`age` 标签，键由内层标签决定）；边界 `TestDecode_TaggedStructPointer_NilFromStructToMap`、`TestDecode_UntaggedStructPointer_FromStructToMap` |
| `,squash` 展平 | `TestDecode_SquashedContainer_TaggedStructPointer_FromStructToMap`（值容器）、`TestDecode_SquashedPointerContainer_TaggedStructPointer_FromStructToMap`（`*Container` 指针容器）、`TestDecode_SquashedContainer_PointerBoundaries_FromStructToMap`（nil/无标签/标量边界） |
| 显式 TagName（DecoderConfig.TagName） | `TestDecode_TaggedStructPointer_CustomTagName_FromStructToMap`（`conf` 生效）、`TestDecode_TaggedStructPointer_DefaultTagNotTriggeredWithCustomTagName_FromStructToMap`（默认 `mapstructure` 标签不误触发）、`TestDecode_TaggedStructPointer_EmptyTagNameFallsBackToDefault_FromStructToMap`（空 TagName 回退默认） |
| nil/时间类型叶值 | `TestDecode_TimeAndLeafValuePreservation_FromStructToMap`、`TestDecode_NilPointers_NoPanic_FromStructToMap`、`TestDecode_ScalarPointer_FromStructToMap`、`TestDecode_TaggedStructPointer_NilFromStructToMap`、`TestDecode_UntaggedStructPointer_FromStructToMap` |

## 3. 实现正确性核验（验收边界）

- **解引用条件**：`v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct && d.structHasConfigTags(v.Elem().Type())`。`!v.IsNil()` 在 `v.Elem()` 之前短路，nil 指针不进入 `v.Elem()`，不 panic；解引用后落入既有 `case reflect.Struct` 递归转 map 分支，内层字段按 `d.config.TagName` 生成键。
- **叶值保留**：`*time.Time`（time.Time 无导出字段、`structHasConfigTags=false`）、标量指针（`*int`，Elem 非结构体）、无对应配置标签的叶结构指针（`structHasConfigTags=false`）均不满足条件，落入 `default` 分支原样保留（非 nil 保留原指针、nil 保留 nil），不被递归转 map。
- **squash**：既有 squash 解引用（924–928 行）负责展平容器本身（值容器与 `*容器` 指针容器）；容器内字段经 `d.decode(keyName, x.Interface(), …)` 递归再次进入 `decodeMapFromStruct`，新增解引用块作用于容器内带标签指针；展平仅提升内层键到父 map，不改变解引用与键生成规则。
- **TagName**：`structHasConfigTags` 与键名生成（906 行 `f.Tag.Get(d.config.TagName)`）均使用 `d.config.TagName`，未写死默认标签；`NewDecoder` 仅在 `TagName == ""` 时回退 `"mapstructure"`（380–381 行）。
- **断言遵循既有验收边界**：新增用例均断言「时间/标量指针/无对应配置标签的叶结构不被展开、nil 指针不 panic」，与 plan R6/R7/AC7/AC8 一致；未放松任何既有断言（diff 0 删除）。

## 4. 结论

规则 review 通过：变更范围合规（仅 struct→map 路径 + 测试追加 + README 说明）、未引入依赖、未改变 map→struct 反向解码规则、未跳过旧用例、未削弱既有断言、未使用真实外部服务；四类场景（嵌套标签、`,squash` 展平、显式 TagName、nil/时间类型叶值）均有回归且可被 `go test -count=1 ./...` 实际发现并运行。
