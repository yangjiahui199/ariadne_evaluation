# 单元测试报告（unit_test / attempt 0002）

## 结论

**passed** — `go test -count=1 ./...` 退出码 0；`go test -count=1 -cover ./...` statement 覆盖率 89.4%（任务未给定阈值，按实测报告）。

## 命令与结果

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `go test -count=1 ./...` | 0 | `ok  github.com/mitchellh/mapstructure 0.010s` |
| `go test -count=1 -coverprofile=coverage.out ./...` | 0 | `ok  github.com/mitchellh/mapstructure 0.013s  coverage: 89.4% of statements` |
| `go tool cover -func=coverage.out` | 0 | `total: (statements) 89.4%` |

原始命令文本与标准输出见 `test-output.txt`（含 `COMMAND`、`CWD`、`TIMESTAMP_UTC`、输出与 `EXIT_CODE`）。

## 覆盖用例（struct→map 指针字段递归展开）

全部 PASS：

1. `TestDecode_StructToMap_NamedPointerToStructExpanded` — `Child *Inner` 展开为 `map[string]interface{}`，内部 `Name`/`Count` 保留（acc-1）。
2. `TestDecode_StructToMap_TaggedPointerToStructExpanded` — tag 字段以 `visible-nested` 为键展开，`Child` 键不存在，内部 `Name` 保留（acc-2）。
3. `TestDecode_StructToMap_RecursivePointerToStructExpanded` — 递归指针 `Next *Node` 展开为嵌套 map；最内层 nil 指针键存在且保持 nil，不展开（acc-3 / acc-4）。
4. `TestDecode_StructToMap_NilPointerToStruct` — nil 指针：无 omitempty 键存在值为 nil；有 omitempty 省略（acc-4）。
5. `TestDecode_StructToMap_NonStructPointerUnchanged` — `*string`/`*int`/`*[]string` 保持原值不展开（acc-5）。
6. `TestDecode_StructToMap_InnerTaggedFieldsUseInnerTagKeys` — 被展开结构体内部带 tag 字段以 tag 名为嵌套 map 键、无 tag 字段回退字段名，Go 字段名不泄漏（acc-8）。

## 既有测试更新

`TestDecode_StructTaggedWithOmitempty_KeepNonEmptyValues` 中非空指针字段期望由裸指针改为展开后的嵌套 map（acc-7）；全量测试通过。

## 覆盖率口径

- scope：mapstructure 包（模块根目录全部 `.go` 文件），`go test -cover ./...` 的 statement 口径。
- 实测 statement 覆盖率：**89.4%**（`coverage.out` 为原始 profile，`coverage.txt` 为 `go tool cover -func` 输出）。
- 阈值：任务未给定，按实测报告，不虚构达标值。
