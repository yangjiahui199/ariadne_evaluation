完成

prepare 阶段已实际核验并落盘成功结果：

- **CLI**：`dev_sim` 0.2.9 可运行；snapshot 探测成功（`snapshot_id=d49f5bb3…`, `algorithm=sha256`, `entry_count=0`）。
- **三处 skill**：Codex / Claude Code / TraeX 均为 `state=current`，`SKILL.md` 与 `references/snapshot.md` 均存在可读，全部复用、未写入。
- 已写入固定结果 `artifacts/dev-flow/prepare/result.json`：`{"conclusion": "succeeded"}`，并在 `logs/prepare.log` 追加本轮复核记录。

（业务任务“SortMaps 使用同一比较约定”属于后续阶段，本 prepare 阶段仅做工具与 Skill 准备，未改动业务代码。）