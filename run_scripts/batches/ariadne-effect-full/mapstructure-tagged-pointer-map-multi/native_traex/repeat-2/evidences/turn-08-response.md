复核完成，未发现缺陷，本轮未做任何代码或文档改动。

## 逐项 review 结论

**`mapstructure.go`（struct→map 路径）**
- `decodeMapFromStruct` 新增 `case reflect.Ptr`：`v.IsNil()` 短路防 nil panic；`v.Elem().Kind() != reflect.Struct` 排除标量/切片等指针；`!hasConfigTags(...)` 排除无标签叶结构（含 `time.Time`，其字段均未导出）。三者任一成立则原样保留，否则递归展开为映射。
- 抽出的 `decodeMapFromStructValue` 与原 struct 分支逻辑等价（`reflect.New` + `Elem().Set` 拷贝、建同型 map、decode、squash 合并或按键写入），struct 分支行为不变。
- `hasConfigTags` 只统计已导出字段的非空标签，并用 `d.config.TagName`（非写死默认值），支持自定义标签。

**边界一致性**
- nil：`IsNil()` 短路，不调用 `v.Elem()`，无 panic；squash 的 nil 指针路径为既有基线行为，未改动。
- 时间/标量/无标签叶结构：均原样保留，不解引用、不展开。
- 反向解码（`decodeStructFromMap` 等）未触碰，行为不变。

**`mapstructure_test.go`** — 7 个回归用例覆盖：嵌套标签、多字段/多层级、squash、显式 `TagName`、nil/时间/标量/无标签叶值、合并验收场景；断言严格（校验类型与值），无 `t.Skip`、无放松断言、无外部服务。

**`README.md`** — 说明与实现一致：带标签非 nil 指针 → Map（内部标签决定键）；nil、无标签叶结构、时间、标量指针原样保留；`DecoderConfig.TagName` 可配置。示例结果与代码行为相符。

**一致性核查**：`go.mod` 无改动、无 `go.sum` 新增（未引入依赖）；`gofmt -l mapstructure_test.go` 无输出；`go vet ./...` 通过。`mapstructure.go` 的 `gofmt` 差异仅来自仓库原有包文档注释（Go 1.19+ 重排旧式注释），非本次引入。

## 测试结果
- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.010s`

按要求未执行模拟编译、部署、功能测试、AB 或 CD。