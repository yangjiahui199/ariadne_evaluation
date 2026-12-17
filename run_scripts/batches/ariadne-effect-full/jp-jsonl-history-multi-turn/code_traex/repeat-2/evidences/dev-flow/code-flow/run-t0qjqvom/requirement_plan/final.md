完成。

本轮 requirement_plan 阶段已完成并核验通过，固定结果文件已写入：

`artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

**处理概要**（在原计划上「修改」，plan_action=updated）：

1. **保留先前有效需求**：R-001..R-009、R-011、R-013 保持不变；turn 2 已完成且不受影响的 TODO（T-001/T-002/T-004/T-006/T-007/T-009）标记 `implemented`。
2. **细化受影响项**：R-010 升级为「四类记录错误统一报物理行号并遵循 on-error 策略」，R-012 回归测试范围扩展覆盖 on-error。
3. **新增需求**：
   - R-014 `--on-error=stop|skip`（默认 stop，非法取值退出 1）
   - R-015 stop 策略（保留已输出、首个记录错误停止退出 2）
   - R-016 skip 策略（跳过继续、有记录错误最终退出 2）
   - R-017 流读写错误始终停止并退出 3
   - R-018 退出码约定（0/1/2/3）
4. **新增 TODO** T-011..T-015 及对应验收 A-014..A-018，需重验的 T-003/T-005/T-008/T-010 标记 `pending`。

**门禁**：五项（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 passed，已写入 `gate.json`；分析日志写入 `logs/0003-analysis.md`；变更记录追加到 `changes.jsonl`。

**调度决定**：`ab_required=false`、`cd_required=false`（本轮用户明确不需要 AB/CD，也不执行 CI 编译/部署/功能测试）。

`invalidated_nodes = ["implement", "ci_test"]`（turn 3 将修改 jp.go，需重新实现与验证）。