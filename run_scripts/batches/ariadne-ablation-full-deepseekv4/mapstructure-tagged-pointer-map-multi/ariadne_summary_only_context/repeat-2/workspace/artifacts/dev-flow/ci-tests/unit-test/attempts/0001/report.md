# 单元测试与覆盖率报告（unit_test / attempt 0001）

## 结论

**passed** — `go test -count=1 ./...` 退出码 0；`go test -count=1 -cover ./...` statement 覆盖率 89.4%（无给定阈值，按实测报告）。

## 命令与结果

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok github.com/mitchellh/mapstructure 0.009s` |
| `go test -count=1 -cover ./...` | 0 | `coverage: 89.4% of statements` |
| `go tool cover -func=coverage.out` | 0 | `total: (statements) 89.4%` |

## 新增测试（指针字段内部键名导出）

全部 PASS：

1. `TestDecode_StructToMap_NamedPointerToStructExpanded` — `Child *Inner` 展开为 `map[string]interface{}`，内部 `Name`/`Count` 键名保留，不再是 `*Inner` 指针（acc-1）。
2. `TestDecode_StructToMap_TaggedPointerToStructExpanded` — tag 字段以 `visible-nested` 为键展开，`Child` 键不存在，内部 `Name` 保留（acc-2）。
3. `TestDecode_StructToMap_RecursivePointerToStructExpanded` — 递归指针 `Next *Node` 展开为嵌套 map；最内层 nil 指针键存在且保持 nil，不展开（acc-3 / acc-4）。
4. `TestDecode_StructToMap_NilPointerToStruct` — nil 指针：无 omitempty 键存在值为 nil；有 omitempty 省略（acc-4）。
5. `TestDecode_StructToMap_NonStructPointerUnchanged` — `*string`/`*int`/`*[]string` 保持原值不展开（acc-5）。

## 既有测试更新

`TestDecode_StructTaggedWithOmitempty_KeepNonEmptyValues` 中非空指针字段期望由裸指针改为展开后的嵌套 map（与 `TestDecode_StructTaggedWithOmitempty_OmitEmptyValues` 行为一致），全量测试通过（acc-7）。

## 覆盖率口径

- scope：mapstructure 包（模块根目录全部 `.go` 文件），`go test -cover ./...` 的 statement 口径。
- 实测 statement 覆盖率：**89.4%**（`coverage.out` 为原始 profile，`coverage.txt` 为 `go tool cover -func` 输出）。
