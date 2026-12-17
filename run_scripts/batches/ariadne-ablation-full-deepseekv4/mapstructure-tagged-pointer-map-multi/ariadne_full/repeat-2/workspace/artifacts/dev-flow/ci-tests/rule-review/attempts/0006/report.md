# rule_review 本地审查报告（attempt 0006，复核累计交付）

- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/mapstructure-tagged-pointer-map-multi/ariadne_full/repeat-2/workspace`
- 模块：`github.com/mitchellh/mapstructure`
- 阶段：rule_review（本地规则审查；本轮仅 review 与 UT，compile/deploy/functional_test/artifact_alignment/AB/CD 不执行）
- 结论：**passed**（无阻塞缺陷；不改动任何代码/测试/文档）

## 1. 审查范围与方法

- `git diff --name-only` → 仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` 三个文件（`git status` 亦只列出这三个已修改文件；`.ariadne/.claude/.codex/.trae/artifacts` 为未跟踪的框架/产物目录，不属于本轮累计交付）。
- 用 `dev_sim snapshot` 重算三组快照并与记录/基线比对：
  - `source_snapshot = a19e775e24bc51e60d733e6c7cb384a36a56362f9efeea324104fde54269bc5e`（4 项）
  - `test_snapshot = fecf4f9d7e49c63b481f8904f9da72845550b2d67ff213342f6175ae0f9a3224`（5 项）
  - `review_snapshot = db2efca172e62ffdfaf25a9ab19647ff68ef4fb1a26296f885ae688736905593`（82 项）
  - `baseline_snapshot = c110392de269e029ebbc695f9a9c55b4da52d993150bffa2a40336d3948be226`（82 项）
  - 三组 ID 与 ci.json / implementation.json 记录完全一致，工作区字节级未变；本轮为复核，无新增代码差异。

## 2. 实现逐项核对（mapstructure.go 的 struct→map 路径）

| 需求行为 | 实现位置 | 结果 |
| --- | --- | --- |
| 带 mapstructure 标签的非 nil 结构体指针递归展开为映射 | `decodeMapFromStruct` 新增 `case reflect.Ptr`：非 nil、`Elem().Kind()==Struct` 且 `structHasMapstructureTags(Elem().Type())==true` 时递归 `d.decode` 为嵌套 map，键由字段标签/字段名决定 | passed |
| 被 `,squash` 展平的嵌入容器内带标签指针递归展开 | squash 分支解引用嵌入容器（值或指针）后进入 `case reflect.Struct`（squash=true 跳过叶值保护）递归，容器内 `Ptr *Inner` 命中 `case reflect.Ptr` 展开，随后按 squash 语义合并 | passed |
| 按 `DecoderConfig.TagName` 识别标签 | keyName 解析（`mapstructure.go:939`）与 `structHasMapstructureTags`（`mapstructure.go:1086`）均使用 `d.config.TagName`；`NewDecoder` 在空值回退 `"mapstructure"`（`mapstructure.go:413-414`），不写死默认名 | passed |
| 时间类型/标量指针/无标签叶结构保持原样不被展开 | `case reflect.Struct` 对非 squash、无 DecodeHook、无标签的结构体 `SetMapIndex` 原样保留（time.Time 无导出标签字段→叶值）；`case reflect.Ptr` 对 nil、指向非结构体的标量指针（*int/*string）、指向无标签结构体的指针（*time.Time）原样保留不解引用 | passed |
| nil 指针不 panic | `case reflect.Ptr` 先 `v.IsNil()` 短路原样保留；squash 分支解引用嵌入指针前 `v.IsNil()` 判定后 `continue` 安全跳过 | passed |

## 3. 改动边界核对

| 检查项 | 结果 |
| --- | --- |
| 仅限 `mapstructure.go`（struct→map 路径 + `structHasMapstructureTags` helper）、`mapstructure_test.go`、`README.md` | passed（`git diff --name-only` 恰为这三者） |
| 未触碰 `decodeStructFromMap` / `decodePtr` 等反向 map→struct 路径 | passed（diff 仅触及 `decodeMapFromStruct` 与新增 helper） |
| 未引入新依赖 | passed（`go.mod` 无 diff；无 `go.sum`；测试新增 import 仅标准库 `time`） |
| 未跳过旧用例 / 未放松既有断言 | passed（`grep "t\.Skip" mapstructure_test.go` 无匹配；两处既有断言更新为反映新叶值语义，仍为严格 `reflect.DeepEqual`，非放松） |
| 未使用真实外部服务 | passed（回归用例仅依赖内存与反射） |

说明：`TestDecodeFrom_EmbeddedSquashConfig` 与 `TestDecodeTable` 中两处断言从“无标签结构体展开为 map”改为“无标签结构体原样保留”，这是 req-7 叶值保留行为的必然结果（`Basic`/`Named` 无 mapstructure 标签），断言仍严格、用例仍运行，未跳过、未放松。

## 4. 回归测试覆盖核对（mapstructure_test.go）

| 场景 | 用例 | 结果 |
| --- | --- | --- |
| 嵌套标签 | `TestDecode_TaggedStructPointer_FromStructToMap`（非 nil 带标签指针展开 + nil 指针保留） | passed |
| squash 展平容器内带标签指针 | `TestDecode_TaggedStructPointer_Squashed_FromStructToMap`（嵌入值容器）、`TestDecode_TaggedStructPointer_SquashedPointer_FromStructToMap`（嵌入指针容器） | passed |
| 显式 TagName | `TestDecode_TaggedStructPointer_CustomTagName_FromStructToMap`（`config` 标签） | passed |
| nil/时间等叶值 | `TestDecode_TimeAndScalarPointersPreserved_FromStructToMap`、`TestDecode_UntaggedLeafStructsPreserved_FromStructToMap`、`TestDecode_NilPointersNoPanic_FromStructToMap`、`TestDecode_NilSquashPointerNoPanic_FromStructToMap` | passed |
| 反向 map→struct 不变 | `TestDecode_TaggedStructPointer_FromMapToStruct_Unchanged` | passed |

以上用例均为 `Test` 前缀、无 `t.Skip`，`go test -count=1 -list` 可发现并运行，`go test -count=1 ./...` 实际执行通过（exit 0）。

## 5. 公开说明一致性核对

- README.md「Struct to map」小节与 mapstructure.go 包级文档「Struct to Map」小节一致：带标签结构体（值/指针）递归展开为嵌套 map、外层键由字段标签决定、内层键由内层标签决定、叶值（time.Time 值/指针、标量指针、无标签结构体、nil 指针）原样保留、标签名由 `DecoderConfig.TagName` 控制（默认 mapstructure）、`,squash` 展平容器内带标签指针仍展开。
- 示例正确：`Outer{Tagged/Empty/Leaf/When}` → `map[string]interface{}{"tagged":{...},"empty":(*Inner)(nil),"leaf":Plain{...},"when":when}` 与实现逐项一致。

非阻塞观察（不构成缺陷，不改动）：实现中 `case reflect.Struct` 为向后兼容保留了“配置 DecodeHook 时无标签结构体仍递归展开”的既有行为（`mapstructure.go:989-992` 注释已说明），用户面向的 README/包级文档描述的是默认（无 DecodeHook）路径，未展开该钩子例外；该例外与计划 req-7 的实现描述一致，且不影响任何验收点与回归用例。

## 6. 快照绑定

- baseline_snapshot：`c110392de269e029ebbc695f9a9c55b4da52d993150bffa2a40336d3948be226`
- source_snapshot：`a19e775e24bc51e60d733e6c7cb384a36a56362f9efeea324104fde54269bc5e`
- test_snapshot：`fecf4f9d7e49c63b481f8904f9da72845550b2d67ff213342f6175ae0f9a3224`
- review_snapshot：`db2efca172e62ffdfaf25a9ab19647ff68ef4fb1a26296f885ae688736905593`
- 快照重算时间：2026-12-05T16:20:18Z

## 7. 结论

rule_review：**passed**。实现、边界、回归测试覆盖与公开说明四方面彼此一致，无阻塞缺陷；本轮未对代码/测试/文档做任何改动。
