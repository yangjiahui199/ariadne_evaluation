# rule_review 本地审查报告（attempt 0004）

- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/mapstructure-tagged-pointer-map-multi/ariadne_full/repeat-2/workspace`
- 模块：`github.com/mitchellh/mapstructure`
- 阶段：rule_review（本地规则审查；仅 review 与 UT 在本轮范围，compile/deploy/functional_test/artifact_alignment/AB/CD 均不执行）
- 结论：**passed**

## 1. 审查范围与方法

- `git diff --name-only` → 仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` 三个文件（`git status` 亦只列出这三个已修改文件；`.ariadne/.claude/.codex/.trae/artifacts` 为未跟踪目录，不属于本轮变更）。
- 用 `dev_sim snapshot . --exclude artifacts --manifest --json` 重算 review 快照，与 `artifacts/dev-flow/worktree/baseline.json` 逐文件比对：82 项一致，新增 0、删除 0、内容变化仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` 三文件。
- 无 forbidden 文件被触碰，无业务文件新增/删除，无新依赖。

## 2. 允许范围与依赖核查

| 检查项 | 结果 |
| --- | --- |
| 仅改动 `mapstructure.go`（struct→map 路径）、`mapstructure_test.go`、`README.md` | passed |
| 未触碰 forbidden（decode_hooks.go / error.go / go.mod / CHANGELOG.md / LICENSE 等） | passed |
| 未引入新依赖（`go.mod` 无 diff，`go.sum` 不存在；测试新增 import 仅为标准库 `time`） | passed |
| 未使用真实外部服务（新增用例全部为内存 struct/map 构造，无网络/外部调用） | passed |

## 3. 反向 map→struct 解码规则未变

- 变更仅落在 `decodeMapFromStruct`（struct→map 路径，`mapstructure.go:889`）与新增 helper `structHasMapstructureTags`（`mapstructure.go:1047`）。
- 反向路径 `decodeStructFromMap`（`mapstructure.go:1307`）与 `decodePtr`（`mapstructure.go:1060`）diff 未触及。
- 新增反向用例 `TestDecode_TaggedStructPointer_FromMapToStruct_Unchanged` 显式验证 map→struct 行为不变，并在 `go test` 中通过。

## 4. 未跳过旧用例 / 未放松断言

- 全文件无 `t.Skip` / `t.SkipNow`；无删除或注释掉的旧用例。
- 因叶值保留规则（无标签结构体在 struct→map 中由「展开为 map」改为「原样保留为结构体值」），两处既有 **struct→map** 断言被同步修正以匹配新行为（非反向路径）：
  - `TestDecodeTable` 的「embedded struct input」用例：期望 `Basic` 由嵌套 map 改为 `Basic{...}` 结构体值（含 `vsilent:true`，因原样保留整结构体）。
  - `TestDecodeFrom_EmbeddedSquashConfig` 的 `Named` 断言：由 `map[string]interface{}{"Vstring":"baz"}` 改为 `Basic{Vstring:"baz"}`。
- 上述修正仍完整断言目标值（`baz`/各字段），非削弱断言；反向 map→struct 用例未被改动。

## 5. 核心逻辑审查（mapstructure.go 的 struct→map 路径）

### 5.1 带标签结构体指针递归展开（嵌套标签）

新增 `case reflect.Ptr`（`mapstructure.go:999`）：对非 nil、`v.Elem().Kind()==Struct` 且内层类型存在配置标签（`structHasMapstructureTags`）的结构体指针，按既有 `case reflect.Struct` 的递归模式解码为嵌套 map 挂到 `keyName` 下；内层键由内层 struct 的标签决定。

### 5.2 `,squash` 展平的嵌入容器内带标签结构体指针

- `,squash` 展平处理（`mapstructure.go:909-940`）：含 squash 标签时，若为结构体指针则安全解引用（nil 跳过、非 nil 且 elem 为 struct 才 `v = v.Elem()`），再强制为 struct。
- 容器走 `case reflect.Struct`（squash=true，跳过叶值保护分支）递归解码后按 squash 语义合并进父 map；容器内 `Ptr *Inner` 命中 `case reflect.Ptr` 被递归展开。容器展平与内部带标签指针展开正确叠加。
- 测试覆盖值容器与指针容器两种形态。

### 5.3 显式 DecoderConfig.TagName 标签识别

- keyName 解析沿用 `f.Tag.Get(d.config.TagName)`（`mapstructure.go:906`）；新增 `structHasMapstructureTags` 同样使用 `f.Tag.Get(d.config.TagName)`（`mapstructure.go:1053`），未写死 `"mapstructure"`。
- `TestDecode_TaggedStructPointer_CustomTagName_FromStructToMap` 以 `TagName: "config"` 验证。

### 5.4 nil 指针与时间/标量指针叶值不被递归展平

- `case reflect.Struct` 保护（`mapstructure.go:960-964`）：非 squash、无 DecodeHook 且类型无配置标签时原样保留为叶值（覆盖 `time.Time` 值、无标签叶结构）。
- `case reflect.Ptr` 保护（`mapstructure.go:1006-1010`）：nil、elem 非 struct、或内层类型无标签时原样保留指针（覆盖 `*time.Time`、`*int`、`*string`、`*Leaf`）。
- squash 分支 nil 指针安全跳过（`mapstructure.go:927-930`）；`case reflect.Ptr` 先 `v.IsNil()` 短路，nil 指针不 `Elem()` 解引用、不 panic。
- `structHasMapstructureTags` 仅遍历导出字段（`f.PkgPath==""`）；`time.Time` 字段全部未导出，判定为无标签叶值。

## 6. 回归测试四类场景覆盖核对

| 场景 | 用例 |
| --- | --- |
| 嵌套标签 | `TestDecode_TaggedStructPointer_FromStructToMap`、`TestDecode_UntaggedLeafStructsPreserved_FromStructToMap` |
| 被 `,squash` 展平的嵌入容器内带标签结构体指针 | `TestDecode_TaggedStructPointer_Squashed_FromStructToMap`、`TestDecode_TaggedStructPointer_SquashedPointer_FromStructToMap` |
| 显式 DecoderConfig.TagName 标签识别 | `TestDecode_TaggedStructPointer_CustomTagName_FromStructToMap` |
| nil 指针与时间/标量指针叶值不被递归展平 | `TestDecode_TimeAndScalarPointersPreserved_FromStructToMap`、`TestDecode_UntaggedLeafStructsPreserved_FromStructToMap`、`TestDecode_NilPointersNoPanic_FromStructToMap`、`TestDecode_NilSquashPointerNoPanic_FromStructToMap` |

反向不变：`TestDecode_TaggedStructPointer_FromMapToStruct_Unchanged`。全部 9 个新增用例经 `go test -count=1 -v -run ...` 逐一 RUN→PASS，无 skip。

## 7. 快照绑定

- baseline_snapshot：`c110392de269e029ebbc695f9a9c55b4da52d993150bffa2a40336d3948be226`
- source_snapshot：`9c87d66b05e1cfa023f3ac316b0ce05ccc5f8824dff14fbdddfe12ce5ca353f7`
- test_snapshot：`fecf4f9d7e49c63b481f8904f9da72845550b2d67ff213342f6175ae0f9a3224`
- review_snapshot：`c04dc25b383fb0c932c4e47198798305c89f11117841ab506192580099de03a8`
- 本轮快照重算时间：2026-12-05T15:31:29Z

## 8. 结论

rule_review：**passed**。实际变更仅限允许的 3 个文件与 struct→map 路径；四类场景均有真实回归用例覆盖并通过；反向 map→struct 解码路径未被改动；未跳过旧用例、未放松断言、未引入依赖、未使用真实外部服务。
