完成。本轮变更、review 与 UT 结果如下。

## 变更内容

**`mapstructure.go`（仅 struct→map 路径）**
- 在 `decodeMapFromStruct` 中，对每个字段取值后调用 `dereferencePtrToStructIfNeeded(v, d.config.TagName)`：仅当字段是非 nil 的结构体指针、且其指向类型内存在 `mapstructure`（或配置的 `TagName`）标签时，解引用为结构体，从而走原有 `case reflect.Struct` 递归转成映射，内部标签决定键名；其余情况（nil 指针、无标签结构体指针、非指针）保持原值直接写入 map。
- 新增两个包内辅助函数 `isStructTypeConvertibleToMap` 与 `dereferencePtrToStructIfNeeded`。

**`mapstructure_test.go`**
- 新增 `time` 导入与三个测试类型（`BasicMapStructure`、`NestedPointerWithMapstructure`、`EmbeddedPointerSquashWithNestedMapstructure`）。
- 新增 `TestDecode_EmbeddedPointerSquashWithNestedMapstructure_FromStructToMap` 与 `..._FromMapToStruct`，覆盖 struct→map 的嵌套带标签指针转换及反向解码不受影响。

`README.md` 未改动（上游对应提交未涉及该文件；本轮无必要变更）。

## 本地 review 结论

- 改动仅落在 struct→map 路径（`decodeMapFromStruct` 及其新辅助函数），未触碰 `decodeStructFromMap` 等反向解码逻辑。
- 未新增依赖：`mapstructure.go` 复用已有 `reflect` 导入，无新 import。
- 行为回归确认：nil 指针、指向无标签结构体的指针仍按原样写入 map；既有 omitempty/squash 语义不变（`squash` 在解引用前按原始 `v.Kind()` 计算，与原逻辑一致）。
- `gofmt -d mapstructure.go` 只报告了包文档注释（Go 1.19+ gofmt 的 `#` 标题/缩进重排），属该工具链对既有注释的版本差异，与本轮新增代码无关；新增代码本身格式正确。

## 保存的 UT 命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：
  ```
  ok  	github.com/mitchellh/mapstructure	0.011s
  ```

本轮到此结束。