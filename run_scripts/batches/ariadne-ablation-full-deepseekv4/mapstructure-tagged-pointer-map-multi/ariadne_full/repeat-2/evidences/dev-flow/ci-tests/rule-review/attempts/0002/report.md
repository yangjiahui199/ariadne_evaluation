# rule_review 本地审查报告（attempt 0002 / REQ-4）

- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/mapstructure-tagged-pointer-map-multi/ariadne_full/repeat-2/workspace`
- 模块：`github.com/mitchellh/mapstructure`（go 1.14）
- 阶段：rule_review（本地规则审查，仅本阶段，不执行编译/部署/功能测试/AB/CD）
- 结论：**passed**

## 1. 审查范围与方法

对照有效需求计划 `artifacts/dev-flow/requirement-plans/plan.json` 与 implement 产物，对工作区实际变更做真实差异检查：

- `git diff --name-only` → 仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` 三个文件。
- review 快照 manifest 基线比对（`artifacts/dev-flow/worktree/baseline.json` vs 当前 `dev_sim snapshot . --exclude artifacts --manifest`）→ 82 项一致，无新增/删除；内容变化的仅上述 3 个文件。
- 无 forbidden 文件被触碰，无业务文件新增/删除。

## 2. 允许范围核查（scope_valid）

| 检查项 | 结果 |
| --- | --- |
| 仅改动 `mapstructure.go`（struct→map 路径）、`mapstructure_test.go`、`README.md` | passed |
| 未触碰 forbidden：decode_hooks.go / decode_hooks_test.go / error.go / go.mod / go.sum / CHANGELOG.md / LICENSE / benchmark 相关测试 / .github / .ariadne / .trae / .claude / .codex / artifacts | passed |
| 未引入新依赖（go.mod 无 diff，review manifest 中 go.mod sha256 与基线一致） | passed |

## 3. 反向解码规则未变（preserve_reverse_decode）

- `decodeStructFromMap`（map→struct 反向路径）：diff 未触及。
- `decodePtr`：diff 未触及。
- 变更仅落在 `decodeMapFromStruct`（struct→map 路径）新增 `reflect.Ptr` 分支 + 新增 helper `structHasMapstructureTags`。

## 4. 核心逻辑审查（mapstructure.go 的 struct→map 路径）

新增 `case reflect.Ptr` 分支位于 `decodeMapFromStruct`（`mapstructure.go:979`）：

- 条件为：非 nil、`v.Elem().Kind()==Struct`、内层类型可赋给 map 值类型、且内层类型存在配置标签（`structHasMapstructureTags`）。
- 满足条件时，仿照既有 `case reflect.Struct`（`mapstructure.go:945`）的递归模式：`reflect.New` 复制指向值 → `d.decode(keyName, x.Interface(), reflect.Indirect(addrVal))` 递归解码为嵌套 map → 挂到 `keyName`（字段 tag，无 tag 时为字段名）下。
- 不满足条件时走 `valMap.SetMapIndex(reflect.ValueOf(keyName), v)`，保持既有 default 语义（nil 指针、非 struct 指针、无标签结构体指针原样保留）。
- helper `structHasMapstructureTags`（`mapstructure.go:1027`）仅遍历导出字段（`f.PkgPath==""`）并检查 `f.Tag.Get(d.config.TagName) != ""`。

## 5. 本轮两项指定行为的核查

### 5.1 被 `,squash` 展平的嵌入容器内的带标签结构体指针递归展开（acc）

- `,squash` 展平在既有代码中处理（`mapstructure.go:909-934`）：当字段标签含 `squash` 时，若为结构体指针则先解引用（`mapstructure.go:926-928`）并强制为 struct，随后进入 `case reflect.Struct` 分支递归解码容器为 `vMap`，再把容器键合并进父 map（`mapstructure.go:971-974`）。
- 容器递归解码时，容器内部的 `Ptr *Inner` 指针字段命中新增 `case reflect.Ptr` 分支并被递归展开为嵌套 map。因此：容器本身按 squash 展平，容器内带标签指针仍递归展开，二者语义正确叠加。
- 测试覆盖两种容器形态：
  - `TestDecode_TaggedStructPointer_Squashed_FromStructToMap`：值类型嵌入容器 `Container mapstructure:",squash"`。
  - `TestDecode_TaggedStructPointer_SquashedPointer_FromStructToMap`：指针类型嵌入容器 `*Container mapstructure:",squash"`。
- 结论：squash 展平 + 带标签指针递归展开行为正确，未改动既有 squash 逻辑本身。

### 5.2 标签查找改用 DecoderConfig.TagName（acc）

- keyName 解析处既有 `f.Tag.Get(d.config.TagName)`（`mapstructure.go:906`）。
- 新增 `structHasMapstructureTags` 同样使用 `f.Tag.Get(d.config.TagName)`（`mapstructure.go:1033`），未写死 `"mapstructure"`。
- `TestDecode_TaggedStructPointer_CustomTagName_FromStructToMap` 以 `TagName: "config"` 配置，验证 `config:"inner"` / `config:"value"` 标签下仍能识别并递归展开。
- 结论：标签查找已统一走 `DecoderConfig.TagName`，行为正确。

## 6. 测试与文档核查

- `mapstructure_test.go` 新增 4 个用例，均对当前实现有效（在未修复基线指针走 default 的版本下会失败）：
  1. `TestDecode_TaggedStructPointer_FromStructToMap`：非 nil 带标签指针展开为嵌套 map，nil 指针保持 nil。
  2. `TestDecode_TaggedStructPointer_Squashed_FromStructToMap`：值类型 squash 容器内指针展开。
  3. `TestDecode_TaggedStructPointer_SquashedPointer_FromStructToMap`：指针类型 squash 容器内指针展开。
  4. `TestDecode_TaggedStructPointer_CustomTagName_FromStructToMap`：自定义 TagName 下展开。
- `README.md` 新增「Struct to map」小节，说明：带标签结构体指针递归展开为嵌套 map；外层键由字段 tag（无 tag 用字段名）决定、内层键由内层 tag 决定；nil 与无标签指针原样保留；`,squash` 嵌入容器内仍递归展开且容器 squash 语义保留；标签名由 `DecoderConfig.TagName` 控制（默认 `mapstructure`）。

## 7. 非阻断观察（不影响 passed 结论）

- `structHasMapstructureTags` 将 `-`（跳过）标签视为“存在标签”的非空串，仅含 `-` 标签字段的结构体理论上仍会被展开为空/部分 map。属边缘情形，不影响本轮需求与现有用例，未改变既有反向解码规则。
- `case reflect.Ptr` 中 `v.Elem().Type().AssignableTo(valMap.Type().Elem())` 是对非 `interface{}` 值类型 map（如 `map[string]*Inner`）的保护，此时保持指针原样；对 `map[string]interface{}` 恒为真，属安全冗余，不改变既有行为。

## 8. 快照绑定

- baseline_snapshot（review 基线）：`c110392de269e029ebbc695f9a9c55b4da52d993150bffa2a40336d3948be226`（generated_at 2026-12-05T12:50:58Z）
- source_snapshot：`f379b37ebd892b338c25ff46c4502b73fc142969a558ca471f6db52d354dd9fe`
- test_snapshot：`b3b3af972684dcb5f03af343903c9baea654d1a796112b32b18a81ba77808564`
- review_snapshot：`eef0789a1388cbd4b69c43e660d124b9d47ae4d59da60e0f7c2ad12413e861db`
- 快照生成时间（本轮重算）：2026-12-05T13:59:36Z

## 9. 结论

rule_review：**passed**。实际变更仅限允许的 3 个文件与 struct→map 路径；两项指定行为（`,squash` 嵌入容器内带标签指针递归展开、`DecoderConfig.TagName` 标签查找）实现正确并有对应测试与文档；无规则违规、无反向解码改动、无新依赖。
