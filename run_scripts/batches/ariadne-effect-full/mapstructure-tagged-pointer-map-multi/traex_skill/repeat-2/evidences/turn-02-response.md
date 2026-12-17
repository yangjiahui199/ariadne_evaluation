已完成本轮。下面是实际变更的本地 review 与 UT 结果。

## 变更内容（3 个文件，仅限允许范围）

**`mapstructure.go`（struct→map 路径）**
- `decodeMapFromStruct` 的 `switch` 新增 `case reflect.Ptr:`：当字段是非 nil、指向含配置标签的结构体的指针时，复用与 `case reflect.Struct` 相同的「指针到 map」间接机制递归解码成 map，由内部标签决定键；nil 指针与指向无标签结构体的指针保持原样存入。
- 新增辅助方法 `structTypeHasTags`：判断结构体类型是否存在带非空 `mapstructure` 标签的导出字段（跳过未导出字段）。

**`mapstructure_test.go`** 新增 3 个 UT：
- `TestDecode_MapFromStruct_TaggedPointerToStruct`：验证 `*Inner`（Inner 字段带 `mapstructure:"value"`）被转成 `map[string]interface{}{"value": "foo"}`。
- `TestDecode_MapFromStruct_UntaggedPointerToStruct`：验证无标签结构体指针保持原指针不变。
- `TestDecode_MapFromStruct_NilPointerToStruct`：验证 nil 指针保持 nil，不被展开。

**`README.md`**：在 Usage 段补充一句说明该 struct→map 指针展开行为。

## 本地 Review 结论
- 短路判断 `v.IsNil() || v.Elem().Kind() != reflect.Struct || !d.structTypeHasTags(...)` 先判 nil，避免 `v.Elem()` 对 nil 指针 panic。
- 未改动反向解码（`decodeStructFromMap` / `decodePtr` / `decodeMapFromMap` 等）及任何依赖。
- squash 指针字段在 tag 解析阶段已先 `v = v.Elem()`，落入原 `case reflect.Struct`，不受新分支影响（`TestDecode_EmbeddedPointerSquash_FromStructToMap` 通过）。
- `NestedPointer`/`EmbeddedPointer` 中指向无标签 `Basic` 的指针保持原样，无行为回退。

## UT 结果
命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/mitchellh/mapstructure	0.010s
```

新增用例单测也逐条通过（`go test -count=1 -run 'TestDecode_MapFromStruct_' -v ./...`，退出码 `0`）。本轮仅完成 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。