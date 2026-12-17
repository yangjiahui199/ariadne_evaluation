# prepare：准备工具

若支持 subagent 且本阶段尚未委派，优先委派它核验工具并写入本阶段记录；已受委派或不支持时直接执行。

- 如果现有 `installation.json` 有完整、仍适用的成功证据，复用它。否则先运行 `dev_sim --version --json`，再用 `dev_sim snapshot . --project-root "$PROJECT_ROOT" --exclude . --json` 核验快照能力，确认返回有效 `snapshot_id`、`algorithm=sha256` 和 `entry_count=0`。
- 用 `dev_sim skill status --agent traex --project-root "$PROJECT_ROOT" --json` 核验项目级 `dev-sim` skill；需要时用同一 CLI 为 TraeX 安装缺失的 skill，或安全更新未被修改的托管版本。此流程不需要为其他 agent 安装。检查实际路径、`SKILL.md`、`references/snapshot.md` 和 `references/tasks.md`；后续平台任务需要 `metrics` 接口，监控按[证据与续跑约定](evidence.md#提交查询与重试)执行。已修改的 skill 可用就复用，不可用且无法安全修复就记录阻塞，不覆盖、不要求确认。
- CLI 不可用时，只从已提供的可信来源修复或安装，再做功能探测。无可信来源时记录具体原因。不要因准备工具而创建平台任务或改动业务代码、工具运行配置。

在 `artifacts/dev-flow/prepare/installation.json` 记录结论、CLI 版本与快照能力、TraeX skill 路径及核验结果。保留版本探测或安装响应作为证据。
