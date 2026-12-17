完成。

requirement_plan 阶段已执行并核验通过，固定结果文件 `artifacts/dev-flow/requirement-plans/result.json` 已写入 `{"conclusion":"succeeded","ab_required":false,"cd_required":false}`。

本轮在既有 plan-0001 上以 `updated` 方式追加 `--max-record-bytes=N` 需求（未新建计划，保留稳定 ID 与未受影响内容）：

- 需求：保留 REQ-001..013，细化 REQ-013（退出 1 扩展为「非法选项值或用法错误」），新增 REQ-014（开关默认 1048576、范围 1..67108864）、REQ-015（原始字节计长不含 LF/CRLF、N 允许/N+1 记录错误、空白行先查长）、REQ-016（超长行 stop/skip 与有界内存、不整条缓存）、REQ-017（旧模式显式传入 `--on-error`/`--max-record-bytes` 报用法错误退出 1）、REQ-018（字节边界/CRLF/空白行/超长恢复测试）。
- 验收：新增 ACC-014..018，并同步扩展 ACC-008、ACC-013。
- TODO：新增 implement 节点 TODO-011..015，更新 TODO-007（ci_test）依赖；已完成 TODO-001..010 保留 completed，新增项置 pending。
- 约束：更新 editable_scope、preserve_legacy、exit_code_contract。

五项门禁全部通过（`gate.json` conclusion=passed）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。程序化核验：18 需求 ↔ 18 验收一一对应、15 个 TODO 的 maps_to/maps_to_acceptance/depends_on 全部有效、依赖无环。

调度决定：`ab_required=false`、`cd_required=false`（本轮未要求实验与发布）。失效范围 `invalidated_nodes=["implement","ci_test"]`，交由后续阶段继续。