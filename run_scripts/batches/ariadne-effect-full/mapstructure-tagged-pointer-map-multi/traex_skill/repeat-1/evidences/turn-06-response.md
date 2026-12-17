完成。本轮在 `mapstructure_test.go` 新增一条可由 `go test -count=1 ./...` 直接发现并运行的回归测试，未改 `mapstructure.go`。

## 本地 review 结论

**本轮实际变更（仅 `mapstructure_test.go`）**
- 新增类型 `ConfigNested`、`ConfigContainer`、`ConfigOuter`（统一使用自定义标签 `cfg`）。
- 新增测试 `TestDecodeFromStructToMap_NestedTagsSquashCustomTagLeafValues`，用一个结构同时覆盖四项要求：
  - **嵌套标签**：`ConfigOuter → *ConfigContainer → *ConfigNested`，断言内层按标签 `nested` 展开成嵌套 map，键为内层标签 `value`。
  - **squash**：嵌入的 `*ConfigContainer` 带 `cfg:",squash"`，其内容被展平进外层 map。
  - **显式 TagName**：通过 `DecoderConfig{TagName: "cfg"}` 构造 decoder（非默认 `mapstructure`）。
  - **nil/时间叶值**：`*time.Time`（`at`）与 `*string`（`extra`）保持为指针、不被递归展平；`Nil *ConfigNested` 保持为 nil 指针、不 panic。
- 断言使用严格的 `reflect.DeepEqual` 精确比较，未跳过旧用例、未放松断言、未使用真实外部服务。
- `gofmt -l mapstructure_test.go` 无输出（格式干净）。
- `mapstructure.go` 本轮无改动；反向解码逻辑不受影响。

## 保存的 UT 命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：
  ```
  ok  	github.com/mitchellh/mapstructure	0.015s
  ```
- 新测试单独运行（`-run 'TestDecodeFromStructToMap_NestedTagsSquashCustomTagLeafValues' -v`）：`PASS`，退出码 `0`。

本轮到此结束。