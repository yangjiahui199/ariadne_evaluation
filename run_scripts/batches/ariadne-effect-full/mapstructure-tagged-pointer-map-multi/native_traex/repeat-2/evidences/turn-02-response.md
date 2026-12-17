本轮已完成。

## 变更内容

**`mapstructure.go`（仅 struct→map 路径）**
- 在 `decodeMapFromStruct` 的字段分发 switch 中新增 `case reflect.Ptr`：当字段是非 nil 且指向「类型内含 `mapstructure` 标签」的结构体时，递归转为嵌套映射；内部标签决定键名。nil 指针、指向无标签结构体的指针仍按原样保留（不改变现有行为）。
- 把原 struct 分支的映射构造逻辑抽成 `decodeMapFromStructValue`，struct 分支与新增指针分支复用，保持原 struct 递归行为不变。
- 新增 `hasConfigTags` 辅助函数，判断结构体类型是否有已导出的带标签字段。

**`mapstructure_test.go`** — 新增 3 个用例：
- `TestDecode_TaggedStructPointer_FromStructToMap`：单层带标签指针展开，验证内部标签决定键。
- `TestDecode_TaggedStructPointer_FromStructToMap_PreservesNilAndUntagged`：nil 指针与无标签指针保持原样。
- `TestDecode_TaggedStructPointer_FromStructToMap_Multi`：多个字段 + 多层级递归展开。

**`README.md`** — 新增「Struct to map」段落说明该行为。

## 本地 review 结论
- 变更严格限定在允许范围，未引入依赖，未改动反向解码逻辑。
- 现有 `TestDecode_StructTaggedWithOmitempty_*`（`*Nested` 无标签指针保持原样）继续通过，说明「仅展开带标签类型」的判定正确。

## 测试结果
- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.009s`

补充说明：`gofmt -l` 会标记 `mapstructure.go`，但差异全部来自仓库**原有**包文档注释（Go 1.19+ 会把旧式 `// Field Tags` 注释重排为 `# Field Tags` 等），并非本次改动引入；新增代码本身格式正确。因超出允许改动范围（非 struct→map 路径），未对此做重排。

按要求未执行模拟编译、部署、功能测试、AB 或 CD。