# rule_review — 叶值保留与 nil 边界轮次（attempt 0004）

- 时间：2026-11-27T20:39:00Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 门禁核对

1. 允许目录 / 禁止文件
   - 允许：`mapstructure.go` 的 struct→map 路径、`mapstructure_test.go`、`README.md`。
   - 实际变更文件（相对基线 `a66b39f5…` 的累计差异）：`README.md`、`mapstructure.go`、`mapstructure_test.go`，全部在允许范围内。
   - `go.mod` 未修改（sha256 `d12bdf0950c494088fd93604ade1596974054ba165729d6ba133633c27daffe3` 与基线一致）；无 `go.sum`（项目无依赖），未引入新依赖。
   - 未新增、未删除任何业务文件；review 清单 13 项与基线 13 项一致，仅内容变化。

2. 变更差异核对（`dev_sim snapshot . --manifest --json` 对比 baseline.json）
   - `README.md`：`0b5e51cb…` → `8cb62c18…`（补充叶值保留与 nil 边界说明；此前 task#3 的 `eb9d02ea…` 再被 task#4 更新）。
   - `mapstructure.go`：`f1cbf5a2…` → `5376cddf…`（`decodeMapFromStruct` 内指针解引用判断 + 新增 `structHasTag` 辅助方法，均属 struct→map 路径；task#4 未再改动该文件，`5376cddf…` 与 task#2 一致）。
   - `mapstructure_test.go`：`7816985a…` → `93331510…`（task#4 追加 `LeafValueConfig` 类型与 `TestDecode_TaggedPointerStructToMap_LeafValues` 边界用例及 `time` 导入）。
   - 其余 10 项（decode_hooks*.go、error.go、go.mod、benchmark/bugs/examples 测试、CHANGELOG/LICENSE/.github 等）哈希与基线完全一致。

3. 反向解码规则（map→struct）保持不变
   - 变更仅触及 `decodeMapFromStruct`（struct→map 方向）与新增只读辅助方法 `structHasTag`。
   - 未修改 `decodeMap`、`decodeStruct`、`decodeStructFromMap`、`decodePtr` 及其他 map→struct 逻辑；反向解码规则不变。

## 逻辑核对（叶值保留与 nil 边界）

递归解引用判定（mapstructure.go:947）：

```
v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct && d.structHasTag(v.Elem().Type())
```

- `structHasTag`（mapstructure.go:1001-1012）遍历导出字段（`f.PkgPath == ""`）并检查 `f.Tag.Get(d.config.TagName)`，要求所指向结构体类型至少一个导出字段携带配置标签，否则返回 false。
- 时间类型（如 `time.Time`）：其字段均为未导出（`PkgPath != ""`），`structHasTag` 返回 false → 不解引用、不展开，保持原 `*time.Time`。
- 标量指针（`*int`/`*string` 等）：`v.Elem().Kind() != reflect.Struct` → 不解引用，保持原指针。
- 无对应配置标签的叶结构指针（如 `*UntaggedSubConfig`）：`structHasTag` 返回 false → 不解引用，保持原指针/原值。
- nil 指针：`!v.IsNil()` 守卫使 nil 指针跳过解引用，走 `default` 分支保留 nil，解码不 panic。

以上与 REQ-IMPL-009（保留叶值）、REQ-IMPL-010（nil 不 panic）一致；`d.config.TagName` 读取未写死默认标签（REQ-IMPL-008）。

## 结论

无允许目录外改动、无禁止文件、无新增依赖、反向解码规则未变更；叶值保留与 nil 边界由 `structHasTag` 判定 + `!v.IsNil()` 守卫保证；规则门禁 passed。
