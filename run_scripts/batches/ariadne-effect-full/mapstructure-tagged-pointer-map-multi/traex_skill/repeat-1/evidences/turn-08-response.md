复核完成，累计交付一致、无缺陷，本轮未做任何代码/文档改动（仅 review + UT）。

## 逐项 review 结论（按允许范围）

**1. `mapstructure.go` — struct→map 路径**
- 唯一功能改动：`decodeMapFromStruct` 中新增 `v = dereferencePtrToStructIfNeeded(v, d.config.TagName)`（`mapstructure.go:943`），位于 squash 判定之后、标签解析之前。
- 新增两个包内辅助函数 `isStructTypeConvertibleToMap` / `dereferencePtrToStructIfNeeded`，语义与上游 v1.5.0 一致：
  - 非 nil 且目标结构含配置标签的指针 → 解引用 → 走 `case reflect.Struct` 递归成 map（内部标签定键）。
  - nil / 无标签结构指针 / `*time.Time` / 标量指针 → 原样写入，不展开、不 panic。
- 全程使用 `d.config.TagName`，无写死 `"mapstructure"`。
- 未触碰 `decodeStructFromMap` 等反向解码逻辑，未新增 import。

**2. `mapstructure_test.go` — 回归测试**
- 新增 9 个类型 + 5 个测试，覆盖：
  - 嵌套标签：`..._FromStructToMap`（默认标签）。
  - squash：上述测试及 `..._CustomTag`、综合回归均含 `,squash`。
  - 显式 TagName：`..._CustomTag`（`custom`）、综合回归（`cfg`）。
  - nil/时间/标量叶值：`TestDecodeToMap_PreservesLeafPointersAndNil` 与 `TestDecodeFromStructToMap_NestedTagsSquashCustomTagLeafValues`。
  - 反向解码不变：`..._FromMapToStruct`。
- 断言使用严格 `reflect.DeepEqual` / 类型断言，未跳过旧用例、未放松断言、未使用外部服务。

**3. 说明（`mapstructure.go` 包级公开注释）**
- 新增 “Decoding Structs to Maps with Tagged Pointers” 小节：给出非 nil 带标签指针 → Map 示例，并明确区分 nil、无相应标签的结构指针（`*time.Time` 等叶类型）与标量指针的边界；与实现行为完全一致。

**4. 范围与依赖**
- 变更仅限 `mapstructure.go`（struct→map 路径 + 公开说明）与 `mapstructure_test.go`；无新依赖；`README.md` 未动（说明落在公开 godoc）。`.trae/` 为起始即存在的未跟踪目录，非本次改动。

**说明（非缺陷）**：`isStructTypeConvertibleToMap` 的 `checkMapstructureTags` 形参在当前唯一调用点恒为 `true`，其 `false` 分支为死代码——这与上游 v1.5.0 源码逐字一致，保持原样不另行改动。

## 保存的 UT 命令、退出码与结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：
  ```
  ok  	github.com/mitchellh/mapstructure	0.010s
  ```
- 新增 5 个测试单独运行（`-run '...' -v`）：全部 `PASS`，退出码 `0`。

本轮到此结束。