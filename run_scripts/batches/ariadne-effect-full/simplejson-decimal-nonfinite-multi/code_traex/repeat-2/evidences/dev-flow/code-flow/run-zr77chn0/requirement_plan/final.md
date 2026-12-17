完成。

本轮 `requirement_plan` 阶段已完成并核验通过：

- **语义判断**：既有 `plan.json` 是首条“背景记录”（`created`），本轮 task 已推进为实际实施指令（明确主体为纯 Python 编码器、新增本地构建/测试命令与“只 review+UT、不 AB/CD”等流程约束），因此在原计划上**修改**（`plan_action=updated`），保留稳定 ID（req-1..4 / acc-1..6 / todo-1..5）。
- **需求调整**：req-2 明确“纯 Python 编码器为主体”的 allow_nan/ignore_nan 语义；req-3 保留双后端一致（范围仍含 `_speedups.c` Decimal 分支）；req-4 追加“build 目录与 .so 不提交”“只 review+UT，不执行模拟编译/部署/功能测试/AB/CD”。未提及的有限 Decimal 精度（req-1）按规则保留。
- **五项门禁** 全部通过（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。
- **调度决定**：`ab_required=false`、`cd_required=false`（task 明确不执行 AB/CD）。
- **业务产物**：已更新 `input.json`、`plan.json`、`plan.md`、`gate.json`、`source-files.json`，追加 `changes.jsonl` 与 `logs/analysis.md` 记录。
- **固定结果**：已写入 `artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`。

本阶段只做需求规划；本地 `build_ext --inplace` 编译与 `unittest discover` 属于后续 implement/ci_test 阶段（已在 plan 中通过 `invalidated_nodes: ["implement", "ci_test"]` 标记需按新指令重验）。