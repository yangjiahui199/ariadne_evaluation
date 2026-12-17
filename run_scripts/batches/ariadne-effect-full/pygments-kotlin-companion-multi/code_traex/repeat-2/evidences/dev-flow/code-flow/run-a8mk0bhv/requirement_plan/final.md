完成。

本轮 `requirement_plan` 阶段已执行完毕并核验通过：

- **需求分析**：当前 task「保留命名 companion 的已有行为」是对既有计划的新增不回归需求，判定为 `updated`，在原 `plan.json` 上追加而非重建。
- **业务产物更新**：
  - `input.json` — 记录本轮 task 原文。
  - `plan.json` — 新增 REQ-5（命名 companion 与普通 class/object 名称保持 `Name.Class`、原本合法的嵌套/结束标点不退化）、AC-9/AC-10/AC-11、TODO-6、DEP-7/DEP-8；`invalidated_nodes` 保持 `["implement", "ci_test"]`。
  - `plan.md`、`gate.json`、`source-files.json`、`changes.jsonl`、`logs/analysis.md` 同步更新。
- **现状实测**：当前 `class` 状态保留 `(kt_id, Name.Class, '#pop')`，`{`->Punctuation+#pop 规则不影响具名声明；`companion object Foo { ... }`、`companion object Factory : Base() { ... }`、`class Foo : Bar(), Baz { ... }`、`class Foo<T : Any> { ... }`、`data class Bar(val y: Int)`、`object Foo { }` 名称均产出 `Name.Class`，无 `Error`，合法标点不退化、源文本按序重建一致。本轮仅需补回归覆盖（TODO-6）并重跑 UT，代码变更与 UT 由 implement/ci_test 阶段执行。
- **五项门禁**（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）经程序化自检全部通过（见 `gate.json`）。
- **固定结果**已写入 `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`（任务明确排除 AB/CD，均写 `false`）。