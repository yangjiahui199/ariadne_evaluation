# rule_review 报告（attempt 0005）

- 阶段: rule_review
- 状态: passed
- source_snapshot: `552b38b12edcbcd7e9c88629f4b7923d382e6381af8cc385fb68d36263d2ce91`
- review_snapshot: `30d9177148ea7fc2b2391e861b7bbdadd635e6593f5c284b97363a438f536141`
- baseline_snapshot: `a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`

## 1. 改动范围

`git diff --name-only` 仅含三个允许文件：

- `README.md`
- `mapstructure.go`
- `mapstructure_test.go`

`go.mod` 未改动，未引入新依赖；测试仅新增标准库 `time` import（不构成新依赖）。

## 2. mapstructure.go 改动边界

- `decodeMap`（struct→map 导出路径）调用处：`decodeMapFromStruct(..., true)`，启用指针展开。
- `decodeMapFromStruct`：新增 `expandPtrStruct bool` 参数，squash 分支对 nil 嵌入指针加 `IsNil()` 守卫后跳过（不再对 nil 调用 `Elem()`）；对非空且指向「容器」结构体（含导出字段）的指针在 `switch` 前解引用展开；`case reflect.Struct` 中对 opaque/标量式叶结构原样写回；新增 `isLeafStruct` 辅助函数（无导出字段视为叶结构）。
- `decodeStruct`（struct→struct 中转路径）调用处：`decodeMapFromStruct(..., false)`，保持该中转路径原行为不变。
- `decodeStructFromMap`（map→struct 正向解码路径）未被修改。

结论：改动仅触及 struct→map 路径及 struct→struct 中转（后者显式传 `false` 保持行为不变），未改变 map→struct 正向解码规则。

## 3. 四类场景回归覆盖核验

| 场景 | 覆盖用例 | 结论 |
| --- | --- | --- |
| 嵌套标签 | `TestDecode_StructToMap_InnerTaggedFieldsUseInnerTagKeys`（内部字段 tag 决定嵌套 map 键名）、`TestDecode_StructToMap_TaggedPointerToStructExpanded`、`TestDecode_StructToMap_NamedPointerToStructExpanded`、`TestDecode_StructToMap_RecursivePointerToStructExpanded` | 覆盖 |
| squash | `TestDecode_StructToMap_SquashedEmbeddedTaggedPointerExpanded`（匿名 struct 嵌入 squash）、`TestDecode_StructToMap_SquashedEmbeddedPointerStructTaggedPointerExpanded`（`*struct` 嵌入 squash） | 覆盖 |
| 显式 TagName | `TestDecode_StructToMap_CustomTagName`、`TestDecode_StructToMap_CustomTagNameOptions`、`TestDecode_StructToMap_DefaultTagNameUnchanged`、`TestDecode_StructToMap_SquashCustomTagTaggedPointer` | 覆盖 |
| nil/时间叶值 | `TestDecode_StructToMap_TimeTypesAreLeafValues`（time.Time 值/`*time.Time`）、`TestDecode_StructToMap_ScalarPointersAreLeafValues`、`TestDecode_StructToMap_OpaqueLeafStructPreserved`、`TestDecode_StructToMap_NilPointerToStruct`、`TestDecode_StructToMap_NilPointersDoNotPanic`、`TestDecode_StructToMap_NonStructPointerUnchanged` | 覆盖 |

## 4. 测试完整性核验

- 可发现/实际运行：新增用例均为标准 `func TestXxx(t *testing.T)`、位于 `mapstructure_test.go`；`grep` 无 `//go:build`/`// +build`/`func TestMain` 过滤；`go test -count=1 -run 'TestDecode_StructToMap' -v ./...` 实际执行到全部 16 个新增用例并 PASS。
- 未跳过旧用例：`grep` 全仓 `*_test.go` 无 `t.Skip`/`t.Skipf`/`t.SkipNow`/`testing.Short`；`go test -count=1 ./...`（不指定 `-run`）全量执行既有用例。
- 未放松既有断言：唯一既有断言变更为 `TestDecode_StructTaggedWithOmitempty_KeepNonEmptyValues` 中 `omittable-nested` 期望由 `&Nested{}` 更新为展开后的 map（`nestedValue`），这是任务明确要求的行为变更对应期望值同步更新，仍为 `reflect.DeepEqual` 全量比对，严格度不低于原断言；无其他既有断言被删除/弱化/注释。
- 未依赖外部服务：`grep` 无 `net/http`、`http.`、`net.Dial`、`os/exec`、`database/sql`、`httptest`、`localhost`/`127.0.0.1` 等；测试 import 仅标准库（`encoding/json`、`io`、`reflect`、`sort`、`strings`、`testing`、`time`），仅内存内构造数据。

## 结论

本地规则 review 无违规，四类场景均有新增回归覆盖，测试完整性约束满足。
