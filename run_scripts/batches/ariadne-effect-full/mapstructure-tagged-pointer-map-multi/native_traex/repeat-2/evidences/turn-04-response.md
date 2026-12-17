本轮已完成。

## 结论：`mapstructure.go` 无需改动

上一轮实现已天然满足本轮四条约束，本轮通过补测确认，无代码缺口：

1. **时间不展开**：`hasConfigTags` 只统计已导出字段的标签；`time.Time` 字段全部未导出 → 返回 false，`*time.Time` 保持原指针。
2. **标量指针不展开**：`case reflect.Ptr` 先判断 `v.Elem().Kind() != reflect.Struct`，`*string`/`*int` 等走 `default` 原样保留。
3. **无标签叶结构不展开**：`*Point`（无标签）→ `hasConfigTags` false → 保留原指针。
4. **nil 不 panic**：条件 `v.IsNil() || ...` 短路，nil 时不会调用 `v.Elem()`，直接保留 nil 指针。
5. **map→struct 不变**：本轮仅加测试与 README，未触碰 `decodeStructFromMap` 等反向解码路径；全量既有用例通过。

## 本轮实际变更

**`mapstructure_test.go`**
- 引入标准库 `time`（非外部依赖）。
- 新增 `TestDecode_TaggedStructPointer_FromStructToMap_PreservesLeaves`，覆盖：`*time.Time`、`*string`、`*int`、无标签 `*Point`、nil `*Inner` 均原样保留、不 panic、不展开。

**`README.md`**
- 明确：标量指针、无标签叶结构（如 `time.Time`）、nil 指针均不展开；字段自身标签仍决定键名。

## 本地 review
- 变更限定在 `mapstructure_test.go` 与 `README.md`，未引入依赖、未改反向解码规则。
- `gofmt -l mapstructure_test.go` 无输出；`go vet ./...` 通过。
- 工作树仅三个已修改文件（`mapstructure.go` 为前几轮累计改动）与既有未跟踪的 `.trae/`。

## 测试结果
- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.009s`

按要求未执行模拟编译、部署、功能测试、AB 或 CD。