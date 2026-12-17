本轮在 `mapstructure.go` 的包级公开说明（Godoc）中补充了新行为文档，未改动任何功能逻辑。

## 文档变更

在 squash 说明之后新增「Nested Struct Pointers」章节（`mapstructure.go:89`）：

- 说明 struct→map 时，带 `mapstructure` 标签的非 nil 结构体指针会被递归转成 map，内部标签决定键名。
- 给出 `Config`/`App` 例子，展示 `App{Config: &Config{Host: "localhost"}}` → `{"config": {"host": "localhost"}}`。
- 明确边界：仅对“通过标签定义键”的 struct 指针展开；nil 指针保持 nil 指针值；无标签的 struct（如 `time.Time`）及标量指针保持原始指针不被展开。

风格与现有文档注释保持一致（4 空格缩进代码块），未引入新功能或依赖。

## 本地 review 结论

- 变更仅限允许范围（`mapstructure.go` 公开说明），纯注释，无行为改动。
- 措辞与当前实现一致：触发条件是“类型内有配置标签”、递归展开、nil/无标签叶值/时间/标量指针不展开。

## 测试结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.010s`