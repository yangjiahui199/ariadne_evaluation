已完成本轮 requirement_plan 阶段。

本轮为 `task#6 新增本需求的自动化回归` 做的处理：

- **语义分析**：task#6 的四类回归（双无表头→REQ-1、多列顺序/输入不可变→REQ-2、不兼容输入→REQ-3 与 AC-4）映射到既有需求；task#6 新增的是命名约束（测试名含 stack）、四类回归的显式验收、不跳过旧用例/不放宽断言/不用真实外部服务的约束，以及“保存命令/退出码/结果”的证据要求。
- **计划修改**（`plan_action=updated`，同一 `plan.json`/`plan.md` 上增量，保留稳定 ID）：
  - 追加 **REQ-4**（自动化回归）、**AC-17..AC-21**、**TODO-7**（依赖 TODO-1/TODO-4）。
  - 约束新增 forbidden（skip/skipif/xfail、放松断言、真实外部服务）、preserve（回归测试名含 stack）、round_scope（执行 `-k stack` UT 并保存命令/退出码/结果）。
  - `invalidated_nodes` 保持 `implement`/`ci_test`。
- **落盘产物**：`input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`、`changes.jsonl`（追加第 6 条）、`logs/analysis.log`（追加记录）。
- **五项门禁**：`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`、`policy_preserved` 全部 passed。
- **调度决定**：`ab_required=false`、`cd_required=false`（task#6 明确不执行 AB/CD）。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

所有 JSON 产物均已校验为合法 JSON。