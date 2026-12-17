完成

已实现本轮 `implement` 阶段并核验通过，固定结果文件已写入 `artifacts/dev-flow/implementations/result.json`（`{"conclusion": "succeeded"}`）。

本轮实际变更与核验摘要：

**代码（mapstructure.go，仅 struct→map 路径）**
- 新增 `structHasExportedField` 辅助函数；在 `decodeMapFromStruct` 的 `reflect.Struct` 分支对无导出字段的叶结构（如 `time.Time`）保留原值，不再展开为空嵌套 map（配置 `DecodeHook` 时保留递归以让 hook 继续生效，避免破坏 `TestDecodeIntermediateMapsSettable`）。
- `,squash` 分支解引用前补 `!v.IsNil()` 判空，nil 嵌入指针不 panic。
- 既有 `structHasTag`（读 `d.config.TagName`）与指针解引用逻辑保持不变；反向 `decodeStructFromMap`/`decodePtr` 未触及。

**测试（mapstructure_test.go）**
- 新增 `TestDecode_LeafValues_FromStructToMap`（时间值、`*time.Time`、`*string`/`*int` 标量指针、无标签叶结构指针保持原样）。
- 新增 `TestDecode_NilEmbeddedPointerSquash_FromStructToMap`（nil 嵌入指针不 panic）。

**README.md** 补充叶值保留、nil 不 panic、反向解码不变的说明。

**验证**
- `go test -count=1 ./...`：退出码 0，结果 `ok github.com/mitchellh/mapstructure`，命令/退出码/输出已存 `logs/go-test.log`。
- `git diff` 仅涉及 `mapstructure.go`、`mapstructure_test.go`、`README.md` 三个允许文件；`go.mod`、`decode_hooks.go`、`error.go` 及其它测试文件未改动、无新增依赖。
- 源码/测试/review 三组快照与实现主记录、门禁、diff、review 均已落盘到 `artifacts/dev-flow/implementations/`。