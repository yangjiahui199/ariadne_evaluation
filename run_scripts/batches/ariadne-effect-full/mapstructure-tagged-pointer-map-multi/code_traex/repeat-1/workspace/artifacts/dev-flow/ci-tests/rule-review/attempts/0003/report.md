# rule_review — squash 与自定义标签验证轮次（attempt 0003）

- 时间：2026-11-27T20:24:02Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- 结论：passed

## 门禁核对

1. 允许目录 / 禁止文件
   - 允许：`mapstructure.go` 的 struct→map 路径、`mapstructure_test.go`、`README.md`。
   - 实际变更文件（相对基线 `a66b39f5…` 的累计差异）：`README.md`、`mapstructure.go`、`mapstructure_test.go`，全部在允许范围内。
   - `go.mod` 未修改（sha256 `d12bdf0950c494088fd93604ade1596974054ba165729d6ba133633c27daffe3` 与基线一致）；无 `go.sum`（项目无依赖），未引入新依赖。
   - 未新增、未删除任何业务文件；review 清单 13 项与基线 13 项一致，仅内容变化。

2. 变更差异核对（`dev_sim snapshot --manifest` 对比 baseline.json）
   - `README.md`：`0b5e51cb…` → `eb9d02ea…`（补充 squash 与自定义 TagName 说明）。
   - `mapstructure.go`：`f1cbf5a2…` → `5376cddf…`（`decodeMapFromStruct` 内新增指针解引用判断 + 新增 `structHasTag` 辅助方法，均属 struct→map 路径；task#3 未改动该文件，`5376cddf…` 与 task#2 一致）。
   - `mapstructure_test.go`：`7816985a…` → `25d1ff02…`（task#3 追加 squash 值嵌入/指针嵌入、自定义 TagName 用例及辅助类型）。
   - 其余 10 项（decode_hooks*.go、error.go、go.mod、benchmark/bugs/examples 测试、CHANGELOG/LICENSE/.github 等）哈希与基线完全一致。

3. 反向解码规则（map→struct）保持不变
   - 变更仅触及 `decodeMapFromStruct`（struct→map 方向）与新增只读辅助方法 `structHasTag`。
   - 未修改 `decodeMap`、`decodeStruct`、`decodePtr` 及其他 map→struct 逻辑。

## 逻辑核对（squash 与自定义 TagName）

- 递归判定：`v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct && d.structHasTag(v.Elem().Type())` 时解引用，复用既有 `case reflect.Struct` 分支生成嵌套 map。
- `structHasTag` 与键名读取均使用 `d.config.TagName`（`DecoderConfig` 默认值为 `mapstructure`），未写死默认标签；`decodeMapFromStruct` 中 `tagValue := f.Tag.Get(d.config.TagName)` 同样按配置标签读取，故 `,squash` 判定与键名均随 TagName 生效。
- squash 路径：值嵌入容器直接走 `case reflect.Struct`；指针嵌入容器在 squash 判定处 `v = v.Elem()`（第 926-928 行）后再进入 struct 分支；递归调用内带标签指针解引用照常生效，展平后嵌套 map 键经 `squash` 分支并入外层 map。

## 结论

无允许目录外改动、无禁止文件、无新增依赖、反向解码规则未变更；squash 与自定义 TagName 场景由既有 struct→map 递归逻辑覆盖；规则门禁 passed。
