完成。

requirement_plan 阶段已按固定串行 dev_flow 执行并落盘：

- **plan_action = updated**：在 plan-0001 上追加本轮「子进程级自动回归测试」需求，未新建计划。
- 新增需求/验收/TODO：REQ-019（子进程级流式输出测试）、REQ-020（子进程级 skip 超长行恢复测试）、REQ-021（临时目录构建二进制、子进程管理/超时/清理、保留原套件与旧模式、不删除失败断言、暴露缺陷即修复），对应 ACC-019..021、TODO-016..018；上一轮 `--max-record-bytes` 已由 implement/ci_test 验证，TODO-011..015 置为 completed。
- 五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部通过，写入 `gate.json`。
- 业务产物已更新：`plan.json`、`plan.md`、`input.json`、`source-files.json`、`changes.jsonl`（追加变更记录）、`logs/04-subprocess-tests.md`。
- 固定结果已原子写入 `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion":"succeeded","ab_required":false,"cd_required":false}`，且已核验 `ab_required`/`cd_required` 为布尔类型、`conclusion` 为 `succeeded`。

调度决定：AB 与 CD 均未要求，`ab_required=false`、`cd_required=false`。