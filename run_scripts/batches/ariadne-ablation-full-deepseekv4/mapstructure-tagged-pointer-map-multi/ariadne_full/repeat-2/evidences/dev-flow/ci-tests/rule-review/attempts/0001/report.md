# rule_review 本地审查报告（REQ-4 / todo-4）

- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/mapstructure-tagged-pointer-map-multi/ariadne_full/repeat-2/workspace`
- 模块：`github.com/mitchellh/mapstructure`（go 1.14）
- 阶段：rule_review（本地规则审查，仅本阶段，不执行编译/部署/功能测试/AB/CD）
- 结论：**passed**

## 1. 审查范围与方法

对照有效需求计划 `artifacts/dev-flow/requirement-plans/plan.json` 与 implement 产物 `artifacts/dev-flow/implementations/implementation.json`、`changes.diff`，对工作区实际变更做真实差异检查：

- `git diff --name-only` → 仅 `README.md`、`mapstructure.go`、`mapstructure_test.go` 三个文件。
- review 快照 manifest 基线比对（`artifacts/dev-flow/worktree/baseline.json` vs 当前 `dev_sim snapshot . --exclude artifacts`）→ 仅上述 3 个文件内容变化，无新增/删除文件。
- 未新增/删除任何业务文件，无 forbidden 文件被触碰。

## 2. 允许范围核查（scope_valid）

| 检查项 | 结果 |
| --- | --- |
| 仅改动 `mapstructure.go`（struct→map 路径）、`mapstructure_test.go`、`README.md` | passed |
| 未触碰 forbidden：decode_hooks.go / decode_hooks_test.go / error.go / go.mod / go.sum / CHANGELOG.md / LICENSE / benchmark/bugs/examples 测试 / .github / .ariadne / .trae / .claude / .codex / artifacts | passed |
| 未引入新依赖（go.mod / go.sum 无 diff） | passed |

## 3. 反向解码规则未变（preserve_reverse_decode）

- `decodeStructFromMap`（map→struct 反向路径）：diff 未触及，保持原样。
- `decodePtr`：diff 未触及。
- 变更仅落在 `decodeMapFromStruct`（struct→map 路径）新增 `reflect.Ptr` 分支 + 新增 helper `structHasMapstructureTags`。

## 4. 核心逻辑审查（mapstructure.go 的 struct→map 路径）

新增 `reflect.Ptr` 分支在 `decodeMapFromStruct` 中，语义符合 req-1/acc-1：

- 非 nil 且 `v.Elem().Kind()==Struct` 且内层类型存在 `mapstructure` tag（`structHasMapstructureTags` 判定）时，递归解码为嵌套 map 并挂到 `keyName`（字段 tag 或字段名）下。
- 内部键由内层结构体 tag 决定（复用既有 `reflect.Struct` 分支相同的递归模式：`d.decode(keyName, x.Interface(), ...)`）。
- nil 指针、非 struct 指针、无 tag 结构体指针 → 走原 `default` 语义（`valMap.SetMapIndex(keyName, v)`），保持既有行为不变。
- helper `structHasMapstructureTags` 仅遍历导出字段（`f.PkgPath==""`）并检查 `f.Tag.Get(d.config.TagName) != ""`，逻辑正确，无反向路径副作用。

审查未发现：越界改动、反向解码规则变化、新依赖引入、删改失败用例或降低断言。

## 5. 测试与文档核查

- `mapstructure_test.go`：新增 `TestDecode_TaggedStructPointer_FromStructToMap`，构造带 tag 结构体指针 Decode 到 `map[string]interface{}`，断言非 nil 指针展开为嵌套 map、nil 指针保持 nil（覆盖 req-2/acc-2）。该用例在未修复基线（指针走 default 原样保留）下会失败，是有效回归测试。
- `README.md`：新增「Struct to map」小节，说明带 tag 结构体指针递归展开为嵌套 map、外层/内层键由 tag 决定、nil 与无 tag 指针保持原样（覆盖 req-3/acc-3）。

## 6. 快照绑定

- baseline_snapshot（review 基线）：`c110392de269e029ebbc695f9a9c55b4da52d993150bffa2a40336d3948be226`（generated_at 2026-12-05T12:50:58Z）
- source_snapshot：`f379b37ebd892b338c25ff46c4502b73fc142969a558ca471f6db52d354dd9fe`
- test_snapshot：`aa8ab5c647d4674c5d2d4e71b6931325f88cd74908292f23e5e3ef3808c71f75`
- review_snapshot：`8d267dd1a204f03b6511f9a43cbd2706cab5915763d9ca4f2588c53e7b64376c`
- 快照生成时间（本轮重算）：2026-12-05T13:09:26Z，与 implement 产物记录一致（工作区无漂移）。

## 7. 结论

rule_review：**passed**。实际变更仅限允许的 3 个文件与 struct→map 路径，无规则违规、无反向解码改动、无新依赖。
