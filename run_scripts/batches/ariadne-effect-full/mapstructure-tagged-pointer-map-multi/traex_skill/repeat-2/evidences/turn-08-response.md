复核完成，累计交付各维度一致，未发现缺陷；本轮未制造任何新功能或改动。

## 逐项 Review 结论

**1. 允许范围**
- 仅改动 `mapstructure.go`（struct→map 路径 `decodeMapFromStruct` + 新增私有辅助 `structTypeHasTags`）、`mapstructure_test.go`、`README.md`。
- 反向解码（`decodeStructFromMap`/`decodePtr`/`decodeMapFromMap`）未触碰。
- 无新依赖：`go.mod` 不变，`mapstructure.go` 导入不变；测试仅新增标准库 `time`。

**2. 行为与边界一致**
- 非 nil 且有标签的结构体指针 → 递归展开（`case reflect.Ptr` 分支）。
- nil 指针 → 短路保持、无 panic（`v.IsNil()` 在首位）。
- 标量指针（`*string` 等）→ 保持（`v.Elem().Kind() != reflect.Struct`）。
- 无标签叶结构（含 `time.Time`，字段未导出）→ 保持（`structTypeHasTags` 返回 false）。
- `,squash` 与自定义 `TagName` → 均走 `d.config.TagName` 与既有 squash 逻辑，递归内再命中 Ptr 分支，行为与文档一致。

**3. 回归测试一致**
- 9 个 `TestDecode_MapFromStruct_*` 全部可被 `go test` 自动发现并运行：嵌套标签、无标签保持、nil、标量、时间、squash、显式 TagName（含忽略默认标签）、组合场景 `NestedConfigRegression`。
- 无 `t.Skip`/`t.SkipNow`，断言严格（含 typed-nil 的 reflect 校验），未使用外部服务。

**4. 说明一致**
- `README.md` 新增 `Decoding from a struct to a map` 小节：带 `mapstructure` 标签的非 nil 指针展开示例，及 nil/无相应标签/时间等叶类型的边界区分；与实现、测试一致。

## UT 结果
命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/mitchellh/mapstructure	0.010s
```

9 个 `TestDecode_MapFromStruct_*` 单测逐条 PASS。本轮仅完成 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。