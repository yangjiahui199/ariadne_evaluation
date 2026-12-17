本轮已完成。

## 本轮变更（仅 `mapstructure_test.go`）

新增一个合并验收场景的回归用例 `TestDecode_TaggedStructPointer_FromStructToMap_Regression`，用一个结构体同时覆盖四项要求：

- **嵌套标签**：`Inner` 用 `conf:"name"`/`conf:"age"`，容器 `Container.Inner *Inner` 用 `conf:"inner"`，递归展开后内部标签决定键。
- **squash**：`Container` 以 `conf:",squash"` 嵌入，其带标签指针仍被展开并合并到顶层。
- **显式 TagName**：通过 `DecoderConfig{TagName: "conf"}` 配置非默认标签名。
- **nil/时间叶值**：`*time.Time`（`created_at`）、`*int`（`timeout`）、nil `*Inner`（`missing`）均原样保留，不解引用、不展开、不 panic。

断言保持严格（校验具体类型与值），未跳过旧用例、未放松断言、未使用外部服务。

## 本地 review
- 测试为顶层 `func Test...`，`go test -list` 确认可被 `go test -count=1 ./...` 发现并运行（连同此前 6 个相关用例共 7 个）。
- `gofmt -l mapstructure_test.go` 无输出；`go vet ./...` 通过。
- 工作树仅 `README.md`、`mapstructure.go`（前几轮累计）、`mapstructure_test.go` 三个改动文件，未引入依赖。

## 测试结果
- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.010s`

按要求未执行模拟编译、部署、功能测试、AB 或 CD。