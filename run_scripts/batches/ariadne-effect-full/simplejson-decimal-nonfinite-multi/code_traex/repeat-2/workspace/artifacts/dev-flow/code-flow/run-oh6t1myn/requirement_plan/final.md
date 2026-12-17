完成。

本轮 `requirement_plan` 已按「修改」路径在原计划上更新并发布成功门禁：

- **语义判断**：task 主体由上一轮「纯 Python 编码器」推进为「默认 C 加速路径」，并新增「嵌套值 + sNaN 覆盖」与「保留扩展可用性、不以强制回退绕过」，属于对现有需求的调整，因此 `plan_action=updated`，保留稳定 ID 与未受影响内容（req-1 有限精度、float 语义、改动范围、不 AB/CD 等）。
- **需求调整**：req-2 主体改为默认 C 加速路径并补嵌套值/sNaN；req-3 补嵌套值与 sNaN 及扩展可用性；req-4 补「不以强制回退绕过」；新增 acc-7（默认 C 路径真实生效 + 无强制回退），acc-2/3/4/6 补嵌套值与 sNaN；todo-2 明确为默认 C 路径主体。
- **五项门禁**：全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。
- **调度决定**：`ab_required=false`、`cd_required=false`（task 明确不执行 AB/CD）。
- **失效范围**：`invalidated_nodes=["implement","ci_test"]`。

已落盘固定最小结果 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

同时更新了 `plan.json`、`plan.md`、`gate.json`、`input.json`、`source-files.json`，并追加 `changes.jsonl` 与 `logs/analysis.md`。