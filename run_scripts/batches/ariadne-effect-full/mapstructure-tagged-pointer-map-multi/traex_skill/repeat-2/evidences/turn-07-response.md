本轮完成。已更新用户可见说明，未新增任何功能。

## 实际变更（仅 `README.md`）

新增 `## Decoding from a struct to a map` 小节，包含：

- **带 `mapstructure` 标签的非 nil 指针变为 Map 的例子**：`Server{Config *Config `mapstructure:"config"`}` 解码后 `Config` 展开为 `{"host": "localhost", "port": 8080}`，键由内部标签决定。
- **边界区分**，明确以下情况保持原样、不递归展平：
  - `nil` 指针；
  - 字段无对应标签的结构体指针（举例 `time.Time`，其字段未导出、无标签）；
  - 叶类型指针（`*string`、`*int` 等标量指针）。
- 说明标签名取自 `DecoderConfig.TagName`，并同样适用于 `,squash` 展平结构内的带标签指针。

未改动 `mapstructure.go`/`mapstructure_test.go` 的功能逻辑。

## 本地 Review 结论
- 示例与实现行为一致（`DecoderConfig.TagName` 默认 `mapstructure`；非 nil + 有标签 → 展开；nil/无标签/标量/时间叶值 → 保留原指针）。
- 仅文档变更，无新增依赖、无反向解码规则改动。

## UT 结果
命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/mitchellh/mapstructure	0.009s
```

本轮仅完成 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。