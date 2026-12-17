# ci_test 本地 review 记录

- 阶段：rule_review（本地规则与差异 review）
- 时间：2026-11-27T20:15:04Z
- 复核人：ci_test Agent
- 基线 review_snapshot：a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1
- 当前 review_snapshot：d98754d7e002ff6c8adecef4dcdddb0a5e501effc79e907e58550f27753f15de

## 1. 变更范围核验（允许目录 / 禁止文件 / 任务规则）

`git diff --stat` 与 `git diff` 确认本轮工作区实际变更仅涉及三个允许文件：

| 文件 | 变更 | 是否允许 |
| --- | --- | --- |
| mapstructure.go | +32 行（struct→map 路径 decodeMapFromStruct + structHasTag 辅助函数） | 允许（仅 struct→map 路径） |
| mapstructure_test.go | +120 行（新增类型与三个测试用例） | 允许 |
| README.md | +9 行（新增 Struct to Map 段落） | 允许 |

- 保护路径 `go.mod`、`decode_hooks.go`、`error.go`、`mapstructure_benchmark_test.go`、`mapstructure_bugs_test.go`、`mapstructure_examples_test.go` 均无改动（`git diff go.mod` 为空）。
- `go.mod` 未变，`module github.com/mitchellh/mapstructure` / `go 1.14` 保持原样，无新增依赖。
- 反向解码规则未改动：`decodeStructFromMap`、`decodeMapFromMap` 及 squash 逻辑不在 diff 中。

## 2. mapstructure.go（struct→map 路径）逐条 review

1. 新增顶层非导出函数 `structHasTag(t reflect.Type, tagName string) bool`：
   - 仅当 `t.Kind()==reflect.Struct` 且存在至少一个导出字段（`PkgPath==""`）带非空 `tagName` 标签时返回 true；
   - 跳过未导出字段，避免把内部字段当作标签依据；
   - 该函数为私有，不污染公共 API。
2. `decodeMapFromStruct` 中，在 `switch v.Kind()` 之前新增解引用（mapstructure.go:970-973）：
   ```go
   if v.Kind() == reflect.Ptr && !v.IsNil() && v.Elem().Kind() == reflect.Struct &&
       structHasTag(v.Elem().Type(), d.config.TagName) {
       v = v.Elem()
   }
   ```
   - 触发条件严格限定为：字段是非 nil 指针、指向结构体、且被指向结构体类型含配置标签；
   - 解引用后落入既有 `case reflect.Struct` 分支，复用嵌套结构体递归解码为嵌套 map，嵌套 map 键由内部字段的 `mapstructure` 标签（无标签回退字段名）决定。
3. 语义边界（与 REQ-2 对齐）：
   - nil 指针：`!v.IsNil()` 拦截，走 `default` 分支写入原始 nil 指针，行为不变；
   - 标量指针（`*string`/`*int`）与非结构体指针：`v.Elem().Kind()!=Struct` 拦截，行为不变；
   - 无标签结构体指针（如 `Nested`、`time.Time`）：`structHasTag` 返回 false，行为不变；
   - squash 判定在解引用之前基于原始 `v.Kind()` 计算，指针字段不会被误判为匿名嵌入结构体。
4. gofmt 说明：`gofmt -l mapstructure.go` 列出该文件，但 `gofmt -d` 显示差异全部位于文件头部既有包文档注释（Go 1.19+ 对旧式 `// Field Tags` / 缩进示例代码的自动重排），与本轮新增代码无关；重排会产生大面积无关 diff 且超出允许范围，故保持原样。新增代码本身格式正确。

## 3. mapstructure_test.go review

- 新增类型：`TaggedPointer`（含 `Vfoo`、`*TaggedBasic` 的 `Vbar`、`*TaggedBasic` 的 `Vnil`）、`TaggedBasic`（`Vstring`/`Vint` 带 `mapstructure:"vstring"`/`"vint"`）、`TaggedPointerDeep`、`TaggedOuter`（`Vname` 带标签 + `Vinner *TaggedBasic`）。
- 新增三个测试：
  - `TestDecode_TaggedPointer_FromStructToMap`：单层带标签指针展开为嵌套 map，断言键为内部标签名 `vstring`/`vint`；
  - `TestDecode_TaggedPointerDeep_FromStructToMap`：多层嵌套逐层展开，断言外层键 `vname` 与内层键 `vstring` 均由内部标签决定；
  - `TestDecode_TaggedPointerNil_FromStructToMap`：nil 指针字段不展开为 map，保持既有语义。
- 用例真实执行且可运行，未删除/弱化任何既有断言，未缩小统计 scope。

## 4. README.md review

新增 “Struct to Map” 段落，与实现一致：非 nil 且指向含 `mapstructure` 标签结构体的指针字段被递归展开为嵌套 map，键由内部标签（回退字段名）决定；nil 指针、非结构体指针、无标签结构体指针保持原样。

## 5. 结论

- 变更严格落在允许范围，无禁止文件改动，无新增依赖；
- 反向解码规则未改动；
- 实现逻辑与需求 REQ-1/REQ-2/REQ-3/REQ-4/REQ-5 一致；
- rule_review 通过（passed）。
