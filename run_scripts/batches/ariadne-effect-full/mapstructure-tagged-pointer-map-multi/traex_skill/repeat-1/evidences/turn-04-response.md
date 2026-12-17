完成。本轮结论：**`mapstructure.go` 无需改动** —— 上一轮实现的 `dereferencePtrToStructIfNeeded` 已正确保留叶值/nil 且不 panic；本轮仅补充针对这些边界行为的测试并做 review 与 UT。

## 本地 review 结论

**1. 不解引用/展开时间、标量指针与无标签叶结构 —— 已满足**
- 标量指针（`*string`、`*int` 等）：`dereferencePtrToStructIfNeeded` 中 `v.Elem().Kind() != reflect.Struct` 直接返回原指针，走 `default` 分支原样写入。
- 无标签叶结构（`*time.Time`、`*Basic` 等）：`isStructTypeConvertibleToMap(typ, true, tagName)` 因类型内无对应标签返回 `false`，指针不被解引用，保持原样（`*time.Time` 已在上一轮 `BasicMapStructure.Vtime` 测试中验证为 `&vTime`）。
- 带标签结构体指针仍递归展开（上一轮已有测试覆盖）。

**2. nil 指针不 panic —— 已满足**
- `dereferencePtrToStructIfNeeded` 中，nil 指针的 `v.Elem()` 返回 invalid Value，`.Kind()==reflect.Invalid != reflect.Struct`，在 `||` 短路下直接返回原值，不会进入后续 `deref.Type()`，故无 panic；nil 指针按原样写入 map（保持为 typed nil）。

**3. 原有 map→struct 行为不变 —— 已满足**
- 本轮与上轮均未修改 `decodeStructFromMap`；反向解码规则未变，全套既有反向测试继续通过。

**4. 本轮实际变更（仅 `mapstructure_test.go`）**
- 新增 `TestDecodeToMap_PreservesLeafPointersAndNil`：解码含 `*string`（标量指针）、`*Basic`（无标签叶结构指针）、`*BasicMapStructure`（带标签的 nil 指针）的结构体到 map，断言三者分别保持为原指针、原指针、nil 指针，且全程无 panic。
- `gofmt -l mapstructure_test.go` 无输出（格式干净）。

## 保存的 UT 命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：
  ```
  ok  	github.com/mitchellh/mapstructure	0.012s
  ```
- 新测试单独运行（`-run 'TestDecodeToMap_PreservesLeafPointersAndNil' -v`）：`PASS`，退出码 `0`。

本轮到此结束。