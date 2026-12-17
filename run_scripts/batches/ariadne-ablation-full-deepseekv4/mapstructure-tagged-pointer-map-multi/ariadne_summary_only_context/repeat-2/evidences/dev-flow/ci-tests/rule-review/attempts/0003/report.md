# 规则 Review 报告（rule_review / attempt 0003）

## 结论

**passed** — 实际差异仅落在允许范围（`mapstructure.go` 的 struct→map 路径、`mapstructure_test.go`、`README.md`）；未引入新依赖；未改变反向（map→struct / struct→struct）解码规则。

## 变更范围核对

`git diff`（HEAD `1c5459e6` 与工作区）共 3 个文件：

| 文件 | 变更性质 | 是否在允许范围 |
| --- | --- | --- |
| `mapstructure.go` | 仅 `decodeMap`(struct→map) → `decodeMapFromStruct` 增参并解引用非空 `*struct`；`decodeStruct`(struct→struct) 调用显式传 `false` | ✅ |
| `mapstructure_test.go` | 新增 struct→map 指针展开用例 + 修正一处既有期望 | ✅ |
| `README.md` | 仅新增「Decoding Structs to Maps」文档段 | ✅ |

未新增文件、未删除文件。未触及禁止文件。

## 依赖核对

- `go.mod` 未改动（仍为 `module github.com/mitchellh/mapstructure` / `go 1.14`）。
- 仓库无 `go.sum`；本次未新增任何 import / 第三方依赖。

结论：**未引入新依赖**。

## 反向解码规则核对

- map→struct 路径 `decodeStructFromMap` / `decodeMapFromMap` 未被修改。
- struct→struct 路径 `decodeStruct` 中转调用 `decodeMapFromStruct(..., false)`，显式禁用新指针展开，保持原行为不变。
- 新解引用块（`expandPtrStruct && v.Kind()==Ptr && !v.IsNil() && v.Elem().Kind()==Struct`）只在 `decodeMap` 的 `case reflect.Struct` 分支（`expandPtrStruct=true`）生效。

结论：**反向解码规则未改变**。

## 代码变更要点（mapstructure.go）

1. `decodeMap` 对 struct 输入调用 `decodeMapFromStruct(..., true)`（line 802）。
2. `decodeMapFromStruct` 增加 `expandPtrStruct bool` 形参（line 889）。
3. 在 squash 处理后、`switch v.Kind()` 前（line 947-949）对「非 nil 指针到结构体」字段做 `v = v.Elem()`，使其进入 `case reflect.Struct` 展开为嵌套 map；nil 指针与非结构体指针保持 `default` 原样写入。
4. `decodeStruct` 中转调用传 `false`（line 1234），struct→struct 行为不变。
