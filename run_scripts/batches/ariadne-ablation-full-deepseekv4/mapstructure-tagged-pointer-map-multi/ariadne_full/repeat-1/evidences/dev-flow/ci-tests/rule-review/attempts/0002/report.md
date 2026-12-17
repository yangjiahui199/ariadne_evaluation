# rule_review 报告（attempt 0002）

基线：git HEAD `38f3a777d1f8ee782e4f3583233a02c75bced722`（"Benchmark baseline"，原始未修改上游）。

本次 review 对应当前代码（plan revision 3，含 R6 叶值保留与 R7 nil 指针不 panic 的增量调整）。
快照：source_snapshot `3dc541fd…`、test_snapshot `a0f33272…`、review_snapshot `84cd768b…`、baseline_snapshot `a66b39f5…`。

## 1. 变更范围核验（AC3 / C1–C5）

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| 仅允许文件被改动 | PASS | `git diff --name-only` 仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` |
| go.mod / go.sum 无差异 | PASS | `git diff -- go.mod go.sum` 为空；仓库不存在 go.sum |
| 无新增依赖 | PASS | go.mod 无变化；新增代码仅使用 `reflect`/`strings`（既有标准库 import），无新 import |
| 生产改动仅限 struct→map 路径 | PASS | mapstructure.go 仅两处新增：`decodeMapFromStruct` 内解引用块（943–953 行）+ 新辅助方法 `structHasConfigTags`（1003–1019 行）；未触碰 `decodeStructFromMap`/`decodeMapFromMap`/`decodePtr`/`decode_hooks.go`/`error.go` 等 |
| 测试仅追加、未修改/删除现有用例 | PASS | mapstructure_test.go 仅文件末尾追加 12 个新测试函数，diff 中无现有测试函数被改动 |
| README 仅补充 struct→map 说明 | PASS | 仅新增 "Struct to Map" 一节，未改动其他内容 |
| 未改变反向解码规则 | PASS | 改动仅在 struct→map 方向（`decodeMapFromStruct` 及其直接辅助 `structHasConfigTags`）；map→struct 方向的 `decodeStructFromMap`（1268 行起）及其 tag 解析未被修改 |

## 2. 实现正确性核验（R1/R4/R5/R6/R7，AC1/AC2/AC5/AC6/AC7/AC8）

- R1/AC1/AC2：解引用条件 `v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct && d.structHasConfigTags(v.Elem().Type())` 与 R1 三条件一致（非 nil、Elem 为结构体、Elem 类型内含配置标签）。`!v.IsNil()` 在 `v.Elem()` 之前短路，避免 nil 指针 panic。解引用后 `v.Kind()` 变为 `reflect.Struct`，复用既有 `case reflect.Struct` 递归转 map 分支（957–989 行），内层字段的 `d.config.TagName` 标签成为嵌套 map 键。nil 指针、无标签结构体指针、标量指针（`*int`）均不满足条件，落入 default 分支保持原指针或 nil，不 panic（AC2）。
- R4/AC5：squash 路径已落地——`decodeMapFromStruct` 既有 squash 解引用（924–928 行，`v.Kind() == reflect.Ptr && v.Elem().Kind() == reflect.Struct` → `v = v.Elem()`）负责展平容器本身（值容器与 `*容器` 指针容器）；容器内字段经 `d.decode(keyName, x.Interface(), …)`（974 行）递归再次进入 `decodeMapFromStruct`，新增的解引用块（949–953 行）在递归层作用于容器内的带标签指针。展平仅将内层键提升到父 map（983–986 行），不改变指针解引用与内层键生成规则。新增 3 个 squash 测试（值容器/指针容器/边界）覆盖正向与 nil/无标签/非结构体指针边界（AC5）。
- R5/AC6：`structHasConfigTags` 使用 `d.config.TagName`（1014 行，未写死默认标签）；键名生成 `tagValue := f.Tag.Get(d.config.TagName)`（906 行）同样使用配置标签。`NewDecoder` 仅在 `TagName == ""` 时回退 `"mapstructure"`（380–381 行）。自定义 `TagName="conf"` 时仅 `conf` 标签参与判定与键名，仅带默认 `mapstructure` 标签的字段不被展开（新增 3 个自定义 TagName 测试覆盖：conf 生效、默认标签不误触发、空 TagName 回退）。
- R6/AC7：解引用判定仅当「非 nil + Elem 为结构体 + Elem 类型含当前配置标签」成立时展开。`*time.Time`（time.Time 无导出字段，`structHasConfigTags` 返回 false）、标量指针（`*int`，Elem 非结构体）、无配置标签叶结构指针（`structHasConfigTags` 返回 false）均落入 default 分支原样保留（非 nil 保留原指针、nil 保留 nil），不被递归转为 map。新增 `TestDecode_TimeAndLeafValuePreservation_FromStructToMap` 覆盖（AC7）。
- R7/AC8：解引用判定以 `v.IsNil()` 短路保护，nil 指针（nil 带标签结构体、nil 无标签结构体、nil *time.Time、nil *int）不进入 `v.Elem()`，落入 default 分支以 nil 保留，不 panic。squash 对 nil 非结构体指针的既有报错（返回 error，非 panic）行为不变。新增 `TestDecode_NilPointers_NoPanic_FromStructToMap` 覆盖（AC8）。

## 3. 非阻塞观察（不影响本次结论）

- 解引用仅对赋值目标为 `map[string]interface{}`（指针可赋值给 `interface{}`）的路径生效；对类型化 map 值（如 `map[string]map[string]interface{}`）的既有 assignable 检查仍在解引用前（902–904 行），属既有行为，不在本次范围。
- `structHasConfigTags` 仅检查直接导出字段的标签；匿名嵌入且自身无标签、但内部字段带标签的指针不会被展开，与「至少一个导出字段带标签」的文档语义一致，非回归。

## 结论

规则 review 通过：变更范围合规（仅 struct→map 路径 + 测试追加 + README 说明）、未引入依赖、未改变反向解码规则，squash 容器内带标签指针、DecoderConfig.TagName 判定、叶值保留与 nil 指针不 panic 均已正确落地。
