# Rule review (attempt 0006)

Scope: local review of the current working-tree diff for the `Decode from struct to
map` change, checking change implementation / boundary handling / regression tests /
documentation for consistency and scope compliance. Verdict: **FAIL**.

## 0. Conclusion (per required item)

| 项 | 结论 | 说明 |
| --- | --- | --- |
| 改动实现（change implementation） | 范围内（仅文档） | 仅 `README.md` 改动（+82 行）；`mapstructure.go`、`mapstructure_test.go`、`go.mod` 与 HEAD 字节一致，代码与测试已回退至基线，无新依赖、无功能变更 |
| 边界处理（boundary handling） | 不一致 | README 声称“非 nil 且指向带配置标签结构体的指针被递归转换为嵌套 map”，但当前代码无该分支，指针字段被原样写入 |
| 回归测试（regression tests） | 缺覆盖 | 带标签指针相关测试已撤销，文档描述的行为无任何测试覆盖；`go test` 通过只是因为没有对应用例 |
| 相关说明（documentation） | 与实现不符 | README 的核心断言与示例输出和实际 `decodeMapFromStruct` 行为相矛盾（已本地实测） |

## 1. Files touched (scope check)

`git diff --stat`（tracked files）只显示一个文件、仅新增：

| file | change |
| --- | --- |
| `README.md` | +82 lines（struct→map 文档段落） |

`git diff` 对 `mapstructure.go`、`mapstructure_test.go`、`go.mod`、`decode_hooks.go`、
`error.go` 均为空——这些文件与 HEAD（`7fc623588ea2fe751b2545640e1177931a7f40ef`）字节一致，
早前带标签指针的功能实现与测试已回退。`git grep` 无 `structHasTaggedField`，且
`decodeMapFromStruct` 内无 `case reflect.Ptr`。

范围结论：本轮候选变更未越出“仅允许修改 README.md（公开说明）”的允许范围，
无代码行为变更、无新依赖。此单项 PASS。

## 2. Documentation vs. actual code behavior (consistency — FAIL)

README 新增段落的核心声明（`## Decoding Structs to Maps` 首段）：

> When decoding from a struct to a map, a non-nil pointer field that points to a
> struct containing at least one exported field with a config tag is recursively
> converted into a nested map.

以及示例输出：

> `"address": map[string]interface{}{"street": "123 Main St", "city": "Springfield"}`

当前代码 `decodeMapFromStruct`（`mapstructure.go:889`）的 `switch v.Kind()` 仅有
`case reflect.Struct` 与 `default` 两个分支；字段为指针（`reflect.Ptr`）时落入
`default`，执行 `valMap.SetMapIndex(reflect.ValueOf(keyName), v)`，即把指针值原样写入，
不做任何解引用或递归展开。本地实测（临时测试，已验证后删除，未留在工作区）：

```
Decode(ZZPerson{Name:"mitchell", Address:&ZZAddress{Street:"123 Main St", City:"Springfield"}, NilAddr:nil}, &result)
RESULT=map[string]interface {}{"address":(*mapstructure.ZZAddress)(0xc00007c1a0), "name":"mitchell", "nil_addr":(*mapstructure.ZZAddress)(nil)}
```

即实际输出为 `"address": (*ZZAddress)(...)`（原始指针），而非 README 声称的嵌套
`map[string]interface{}{"street":..., "city":...}`。因此文档核心断言与示例输出均与
当前实现不符，违反计划约束“文档示例与三类情况说明须与 `decodeMapFromStruct` 实际行为一致”。

其余边界的核对：

- **nil 指针**（`"nil_addr": (*Address)(nil)`）：与 `default` 分支写入类型化 nil 指针一致，实测相符——此项 OK。
- **无相应配置标签的指针 / 叶类型（`*time.Time`、`*int`、`*string`、`*bool`）保留原指针值**：与 `default` 分支一致——此项 OK。
- **`,squash` 展平的嵌入结构指针被解引用展开**：基线代码在 tag 解析段（`mapstructure.go:924-933`）确实对 `,squash` 的嵌入结构指针做 `v = v.Elem()` 后走 `case reflect.Struct` 展开合并；此属基线既有行为，但 README 用“This also applies to … the pointer is expanded into a nested map”的措辞把它挂在“带标签指针展开”这一新特性之下，具有误导性。

问题核心是：文档把“带配置标签的非 nil 指针 → 嵌套 map”这一行为描述为已实现，
但该行为已随实现回退而从代码中移除，只剩文档残留。三类边界中只有“nil / 无标签 /
叶类型保持原行为”成立，而决定性的“带标签指针展开”不成立，因此文档整体与代码不一致。

## 3. Regression tests (consistency — FAIL)

`mapstructure_test.go` 已回退至基线：`grep -n "TaggedPointer\|structHasTaggedField\|TimePointer\|ScalarPointer\|NilPointerInSquash"` 无任何命中
（exit=1），即 `TestDecode_TaggedPointerStructToMap` 等回归用例已全部撤销。文档描述的
“带标签指针 → 嵌套 map”行为在测试集中没有任何覆盖；`go test -count=1 ./...` 退出码 0
仅说明旧用例无回归，不能佐证文档所述新行为成立（该行为若写成用例会失败）。

## 4. Verdict

- 范围（仅文档）与“无新依赖/无代码行为变更”单项通过。
- 但文档核心声明与示例与当前代码行为矛盾，且无回归测试支撑该行为，文档/实现/测试三者不一致。
- 结论：rule_review **FAIL**。最直接缺陷：README 描述了已回退、当前代码并不存在的
  “带配置标签指针递归展开为嵌套 map”行为，需在允许范围内修正文档（删除/改为与实际
  `decodeMapFromStruct` 一致的描述），或恢复对应实现与测试，二者择一后重新 review。
