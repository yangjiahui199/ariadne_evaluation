本轮已完成。

## 本轮变更（仅 `README.md`）

在 `## Struct to map` 段落补充了 `Decode from struct to map` 的公开说明与兼容例子：

- **非 nil 带标签指针 → Map**：`TLS *TLSConfig`（`TLSConfig` 内部字段带 `mapstructure:"cert"`/`"key"`）解码为 `map[string]interface{}{"cert": ..., "key": ...}`，内部标签决定键。
- **nil**：`Backup *TLSConfig`（nil）→ `(*TLSConfig)(nil)`，保持 nil。
- **无相应标签的叶结构**：`Endpoint *Endpoint`（非 nil，但 `Endpoint` 字段无标签）→ 原样保留 `*Endpoint`，不解引用。
- **时间叶类型**：`Restarted *time.Time` → 原样保留 `*time.Time`。

并明确说明 `,squash` 场景同样适用、标签名可由 `DecoderConfig.TagName` 配置。仅更新文档，未新增功能。

## 本地 review
- 变更限定在 `README.md`，未改动任何 `.go` 代码或依赖。
- 示例中的结果注释与实际实现行为一致（与已有 UT 断言一致）。

## 测试结果
- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.010s`

按要求未执行模拟编译、部署、功能测试、AB 或 CD。