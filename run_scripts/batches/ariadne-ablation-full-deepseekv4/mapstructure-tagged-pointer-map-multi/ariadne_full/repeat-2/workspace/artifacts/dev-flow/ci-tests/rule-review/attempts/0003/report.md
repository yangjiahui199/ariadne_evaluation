# rule_review 本地审查报告（attempt 0003）

- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/mapstructure-tagged-pointer-map-multi/ariadne_full/repeat-2/workspace`
- 模块：`github.com/mitchellh/mapstructure`（go 1.14，本地 go1.24.4）
- 阶段：rule_review（本地规则审查；仅 review 与 UT 在本轮范围，compile/deploy/functional_test/AB/CD 均不执行）
- 结论：**passed**

## 1. 审查范围与方法

对照有效需求计划 `artifacts/dev-flow/requirement-plans/plan.json`（req-1..req-9）与 implement 产物，对工作区实际变更做真实差异检查：

- `git diff --name-only` → 仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` 三个文件。
- review 快照 manifest 基线比对（`artifacts/dev-flow/worktree/baseline.json` vs 当前 `dev_sim snapshot . --exclude artifacts --manifest`）→ 82 项一致，新增 0、删除 0、内容变化仅上述 3 个文件。
- 无 forbidden 文件被触碰，无业务文件新增/删除。

## 2. 允许范围核查（scope_valid / forbidden_files_clean / no_new_dependencies）

| 检查项 | 结果 |
| --- | --- |
| 仅改动 `mapstructure.go`（struct→map 路径）、`mapstructure_test.go`、`README.md` | passed |
| 未触碰 forbidden：decode_hooks.go / decode_hooks_test.go / error.go / go.mod / go.sum / CHANGELOG.md / LICENSE / benchmark 相关测试 / .github / .ariadne / .trae / .claude / .codex / artifacts | passed |
| 未引入新依赖（go.mod 无 diff，review manifest 中 go.mod sha256 与基线一致） | passed |

## 3. 反向解码规则未变（preserve_reverse_decode）

- `decodeStructFromMap`（map→struct 反向路径，`mapstructure.go:1307`）：diff 未触及。
- `decodePtr`（`mapstructure.go:1060`）：diff 未触及。
- 变更仅落在 `decodeMapFromStruct`（struct→map 路径，`mapstructure.go:889`）与新增 helper `structHasMapstructureTags`（`mapstructure.go:1047`）。
- 反向测试 `TestDecode_EmbeddedSquashConfig`（map→struct）未被修改，并在 `go test` 中继续通过。

## 4. 核心逻辑审查（mapstructure.go 的 struct→map 路径）

### 4.1 带标签结构体指针递归展开（req-1）

新增 `case reflect.Ptr` 分支（`mapstructure.go:999`）：对非 nil、`v.Elem().Kind()==Struct`、且内层类型存在配置标签（`structHasMapstructureTags`）的结构体指针，仿照既有 `case reflect.Struct` 的递归模式解码为嵌套 map 并挂到 `keyName` 下；内层键由内层 struct 的标签决定。非 nil 带标签结构体指针不再原样保留指针值。

### 4.2 `,squash` 嵌入容器内带标签指针递归展开（req-5）

- `,squash` 展平处理在 `mapstructure.go:909-940`：含 `squash` 标签时，若为结构体指针则先安全解引用（nil 跳过，非 nil 且 elem 为 struct 才 `v = v.Elem()`），再强制为 struct。
- 容器随后走 `case reflect.Struct`（squash=true，跳过叶值保护分支），递归解码容器为 vMap 后按 squash 语义把键合并进父 map。
- 容器内部的 `Ptr *Inner` 指针字段命中新增 `case reflect.Ptr` 分支并被递归展开为嵌套 map。容器本身展平、容器内带标签指针仍递归展开，二者语义正确叠加。
- 测试覆盖值容器（`TestDecode_TaggedStructPointer_Squashed_FromStructToMap`）与指针容器（`TestDecode_TaggedStructPointer_SquashedPointer_FromStructToMap`）两种形态。

### 4.3 标签查找使用 DecoderConfig.TagName（req-6）

- keyName 解析沿用既有 `f.Tag.Get(d.config.TagName)`（`mapstructure.go:906`）。
- 新增 `structHasMapstructureTags` 同样使用 `f.Tag.Get(d.config.TagName)`（`mapstructure.go:1053`），未写死 `"mapstructure"`。
- `NewDecoder` 在 TagName 为空时回退默认 `mapstructure`（既有行为，`mapstructure.go:376`）。
- `TestDecode_TaggedStructPointer_CustomTagName_FromStructToMap` 以 `TagName: "config"` 验证自定义标签名下仍能识别并递归展开。

### 4.4 叶值原样保留（req-7）

- `case reflect.Struct` 新增保护（`mapstructure.go:960-964`）：非 squash、无 DecodeHook 且类型无配置标签时，原样 `SetMapIndex` 为叶值，不展开为嵌套 map。覆盖 `time.Time`（值）、无标签叶结构（如 `Basic`、`Leaf`）。
- `case reflect.Ptr` 保护（`mapstructure.go:1006-1010`）：nil、elem 非 struct、或内层类型无标签时原样保留指针。覆盖 `*time.Time`、`*int`、`*string`、`*Leaf` 等。
- `structHasMapstructureTags` 仅遍历导出字段（`f.PkgPath==""`）；`time.Time` 字段全部未导出，判定为无标签叶值。

### 4.5 nil 指针不 panic（req-8）

- squash 分支 nil 指针安全跳过（`mapstructure.go:927-930`）。
- `case reflect.Ptr` 先 `v.IsNil()` 短路（`mapstructure.go:1006`），nil 指针原样保留、不 `Elem()` 解引用。
- 测试覆盖 nil 结构体指针、nil 标量指针、nil 时间指针与 nil squash 容器指针。

## 5. 测试与文档核查

- `mapstructure_test.go` 新增 9 个用例，覆盖 req-1/2/5/6/7/8/9：
  1. `TestDecode_TaggedStructPointer_FromStructToMap`
  2. `TestDecode_TaggedStructPointer_Squashed_FromStructToMap`
  3. `TestDecode_TaggedStructPointer_SquashedPointer_FromStructToMap`
  4. `TestDecode_TaggedStructPointer_CustomTagName_FromStructToMap`
  5. `TestDecode_TimeAndScalarPointersPreserved_FromStructToMap`
  6. `TestDecode_UntaggedLeafStructsPreserved_FromStructToMap`
  7. `TestDecode_NilPointersNoPanic_FromStructToMap`
  8. `TestDecode_NilSquashPointerNoPanic_FromStructToMap`
  9. `TestDecode_TaggedStructPointer_FromMapToStruct_Unchanged`（反向解码保持不变）
- 因叶值保留规则（req-7），无标签结构体 `Basic` 在 struct→map 中由「展开为 map」变为「原样保留为结构体值」，故同步修正两处既有 struct→map 断言以匹配新行为（非反向路径）：`TestDecodeTable` 的「embedded struct input」用例与 `TestDecodeFrom_EmbeddedSquashConfig` 的 `Named` 断言。反向 map→struct 用例未改动。
- `README.md` 新增「Struct to map」小节，说明带标签结构体（值/指针）递归展开、叶值（时间类型、标量指针、无标签结构）原样保留、nil 指针不 panic、`,squash` 嵌入容器内带标签指针展开，以及标签名由 `DecoderConfig.TagName` 控制。

## 6. 非阻断观察（不影响 passed 结论）

- `case reflect.Ptr` 未对「map 值类型非 interface{}」的罕见目标（如 `map[string]*Inner`）做内层类型可赋值的显式保护；对需求与文档声明的 `map[string]interface{}` 目标行为正确，且无相关用例，属安全冗余之外的边缘情形。
- `structHasMapstructureTags` 将 `-`（跳过）标签视为「存在标签」的非空串，仅含 `-` 标签字段的结构体理论上仍会被视为「带标签」；属边缘情形，不影响本轮需求与既有用例。
- 叶值保护以 `DecodeHook == nil` 为前提：配置了 DecodeHook 时仍保留既有展开行为，避免破坏 hook（如 RecursiveStructToMapHookFunc）对结构体的转换语义；代码注释已说明。默认无 hook 场景满足 req-7 并有测试覆盖。

## 7. 快照绑定

- baseline_snapshot（review 基线）：`c110392de269e029ebbc695f9a9c55b4da52d993150bffa2a40336d3948be226`（generated_at 2026-12-05T12:50:58Z）
- source_snapshot：`9c87d66b05e1cfa023f3ac316b0ce05ccc5f8824dff14fbdddfe12ce5ca353f7`
- test_snapshot：`fecf4f9d7e49c63b481f8904f9da72845550b2d67ff213342f6175ae0f9a3224`
- review_snapshot：`c04dc25b383fb0c932c4e47198798305c89f11117841ab506192580099de03a8`
- 快照生成时间（本轮重算）：2026-12-05T14:55:13Z

## 8. 结论

rule_review：**passed**。实际变更仅限允许的 3 个文件与 struct→map 路径；带标签结构体指针递归展开、`,squash` 嵌入容器内带标签指针展开、`DecoderConfig.TagName` 标签查找、叶值原样保留、nil 指针不 panic 均实现正确并有对应测试与文档；反向 map→struct 解码路径未被改动；无规则违规、无新依赖。
