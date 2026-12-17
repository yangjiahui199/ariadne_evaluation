# 规则 Review 报告（rule_review / attempt 0004）

## 结论

**passed** — 实际差异仅落在允许范围（`mapstructure.go` 的 struct→map 路径、`mapstructure_test.go`、`README.md`）；时间类型、标量指针、无对应标签的叶结构均被作为叶值保留而不被解引用或递归展开；nil 指针不 panic；正向 map→struct 行为保持不变；未引入新依赖；未改变反向解码规则。

## 变更范围核对

`git diff`（HEAD `1c5459e6` 与工作区）共 3 个文件，全部在允许范围：

| 文件 | 变更性质 | 是否在允许范围 |
| --- | --- | --- |
| `mapstructure.go` | 仅 struct→map 路径：`decodeMapFromStruct` 增参 `expandPtrStruct bool`；新增 `isLeafStruct` 助手；squash 对 nil 嵌入指针提前跳过；`decodeMap` 传 `true`、`decodeStruct` 传 `false` | ✅ |
| `mapstructure_test.go` | 新增 struct→map 指针展开/叶值/nil 用例 + 修正一处既有期望值 | ✅ |
| `README.md` | 仅新增「Decoding Structs to Maps」文档段 | ✅ |

未新增文件、未删除文件（工作区 `?? ` 项均为 `.ariadne/`、`.claude/`、`.codex/`、`.dev_sim_data/`、`.trae/`、`artifacts/` 工具/产物目录，非代码变更）。未触及禁止文件。

## 依赖核对

- `go.mod` 未改动（仍为 `module github.com/mitchellh/mapstructure` / `go 1.14`）。
- 仓库无 `go.sum`；本次未新增任何 import / 第三方依赖（仅测试文件新增标准库 `time`）。

结论：**未引入新依赖**。

## 解码规则核对

- 正向 map→struct 路径 `decodeStructFromMap` / `decodeMapFromMap` 未被修改，行为不变。
- 反向 struct→struct 路径 `decodeStruct` 中转调用 `decodeMapFromStruct(..., false)`，显式禁用新指针展开与叶值保留，保持原行为不变。
- 新解引用与叶值逻辑仅在 `decodeMap` 的 `case reflect.Struct` 分支（`expandPtrStruct=true`）生效。

结论：**正向 map→struct 与反向解码规则均未改变**。

## 关键行为逐项确认（mapstructure.go）

1. **指针到结构体展开**：`expandPtrStruct && v.Kind()==Ptr && !v.IsNil() && v.Elem().Kind()==Struct && !isLeafStruct(v.Elem())` 时才 `v = v.Elem()`，进入 `case reflect.Struct` 展开为嵌套 map。
2. **时间类型作为叶值**：`time.Time` 无导出字段，`isLeafStruct` 返回 true；`time.Time` 值字段在 `case Struct` 中因 `isLeafStruct` 直接写入原值，`*time.Time` 指针字段因解引用条件中的 `!isLeafStruct(v.Elem())` 不被解引用，保留为 `*time.Time`。
3. **标量指针作为叶值**：`*string`/`*int`/`*uint`/`*bool`/`*float64` 等 `v.Elem().Kind()!=Struct`，不满足解引用条件，落入 `default` 分支原样写入。
4. **无对应标签的叶结构作为叶值**：无导出字段的 struct（如自定义 `Opaque{hidden string}`）`isLeafStruct` 返回 true，值字段直接保留、指针字段不展开，均不被递归分解。
5. **nil 指针不 panic**：
   - 非 squash 的 nil `*Struct` / 标量 nil 指针：`!v.IsNil()` 不满足，落入 `default`，写入类型化 nil 指针（键保留、值为 nil 指针）。
   - 带 `omitempty` 的 nil 指针：`isEmptyValue`（`getKind`→Ptr→`IsNil`）返回 true，字段被跳过。
   - squash 的 nil 嵌入指针：新增 `if v.IsNil() { continue }` 提前跳过，避免对 nil 指针调用 `Elem()` 后继续处理导致的 panic。
6. **squash 内 tagged 指针递归展开**：squash 解引用后字段仍走统一循环；`expandPtrStruct` 仍为 true，squash 容器内的 tagged `*Struct` 字段在 `case Struct`（非 squash 自身）中展开为嵌套 map，键为自身 tag 名。
7. **TagName 控制**：`f.Tag.Get(d.config.TagName)` 逻辑不变，默认 `mapstructure`，可经 `DecoderConfig.TagName` 改为 `custom`。

## 边界说明

`isLeafStruct` 仅以「结构体无导出字段」判定叶值。对含导出字段的结构体（含空结构体场景外）仍按原有逻辑递归展开；该判定不影响 map→struct / struct→struct 路径（`expandPtrStruct=false` 时不进入该分支）。

结论：**变更范围受控，关键行为均符合预期**。
