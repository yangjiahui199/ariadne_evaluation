完成。

本轮 `requirement_plan` 阶段已执行完毕并核验通过：

- **语义判断**：本次 task（第 4 条）在既有 FIFO 淘汰 + 淘汰竞态优雅处理之上新增「契约保持」需求，判定为 `updated`，在原主计划 `plan.json` 上增量修改，保留全部稳定 ID 与未受影响内容。
- **新增需求** `req-preserve-cache-contracts`：保留 `Parser.purge()`、命中对象复用（`is` 恒等）、正常表达式结果、语法错误原有契约。
- **新增验收** 4 项（purge / 命中对象复用 / 正常结果 / 语法错误），新增 TODO 2 项（契约回归测试 + changelog）。
- **门禁**：五项自检全部 passed（`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`、`policy_preserved`）。
- **调度决定**：task 明确不执行 AB/CD → `ab_required=false`、`cd_required=false`。
- **前置核验**：`prepare/installation.json` 已满足（cli 已安装、snapshot_supported=true、三处 skill 已安装）。

已落盘业务产物：`plan.json`、`plan.md`、`gate.json`、`input.json`、`source-files.json`、`changes.jsonl`（seq 4）、`logs/analysis.log`（第 4 条），并已原子发布固定结果：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

说明：本阶段按分工仅做需求分析与计划（不修改业务代码、不跑 UT）；`python3 -m unittest tests.test_parser tests.test_search` 的本地 review + 单元测试已作为验证方式与约束写入计划，交由后续 implement/ci_test 阶段执行。