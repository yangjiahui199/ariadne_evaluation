完成。

本轮 `requirement_plan` 阶段已执行完毕并核验通过：

- 分析了当前 task（“验证后续样式和下一条声明”）：这是对既有计划的新增下游保证需求，判定为 `updated`，在原 `plan.json` 上追加而非重建。
- 更新业务产物：
  - `input.json` — 记录本轮 task 原文。
  - `plan.json` — 新增 REQ-4（匿名 companion 与所在类结束后，下一条类声明类名不被污染、源文本不丢失）、AC-7/AC-8、TODO-5、DEP-5/DEP-6；`invalidated_nodes` 置为 `["implement", "ci_test"]`。
  - `plan.md`、`gate.json`、`source-files.json`、`changes.jsonl`、`logs/analysis.md` 同步更新。
- 现状实测：当前工作区已修复的 `class` 状态（`{`→Punctuation+`#pop`）对 `class Foo { companion object {...} }` 后接 `data class`/`class<T>`/`object`/`interface`/`sealed class` 均正确产出 `Name.Class`，无 `Error` token，非空白字符拼接与原文一致（源文本不丢失）。本轮仅需补回归覆盖并重跑 UT，代码变更与 UT 由 implement/ci_test 阶段执行。
- 五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部通过。
- 已写入固定结果文件 `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`（AB/CD 均按任务明确排除，写 `false`）。