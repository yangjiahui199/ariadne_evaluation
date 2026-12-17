完成。

本轮 `requirement_plan` 阶段已核验通过并落盘固定结果。要点：

- **结果文件**：`artifacts/dev-flow/requirement-plans/result.json` 写入 `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`，两项调度决定均为布尔值。
- **计划动作**：`updated`（在首条背景计划上修改，非重建）——把本轮任务新增的 **sNaN** 纳入 R2/R3，明确 `allow_nan=True` 时所有 NaN 变体（含 `sNaN`/`-sNaN`）统一输出规范 token `NaN`、±Infinity 输出 `Infinity`/`-Infinity`；AC2/AC3/AC4/AC6 显式纳入 sNaN，T1/T2/T3/T4 补充对应完成条件。
- **新增约束 C5**：验证流程为 `python3 setup.py build_ext --inplace` → `python3 -m unittest discover -s simplejson/tests`，保存命令/退出码/结果；仅 review + UT，不做模拟编译/部署/功能测试/AB/CD，构建产物与 `.so` 不提交。
- **五项门禁全通过**：`requirements_complete` / `acceptance_traceable` / `todos_traceable` / `dependencies_valid` / `policy_preserved`。
- **失效范围**：`invalidated_nodes = ["implement", "ci_test"]`（旧实现与 CI 证据需按新 sNaN 需求重验）。

业务主产物（`plan.json`、`plan.md`、`gate.json`、`input.json`、`source-files.json`、`changes.jsonl`、`logs/analysis.log`）均已同步更新，保留稳定 ID 与未受影响内容。

说明：本轮为需求计划阶段，只做计划更新与门禁核验；实现与 UT 属后续 `implement`/`ci_test` 节点职责，未在本节点执行。