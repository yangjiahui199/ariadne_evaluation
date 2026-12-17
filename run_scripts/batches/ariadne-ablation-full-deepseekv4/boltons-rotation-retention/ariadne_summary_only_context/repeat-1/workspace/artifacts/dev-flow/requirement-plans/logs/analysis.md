# requirement_plan 分析与门禁记录

## 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true、snapshot_supported=true，三处 skill installed=true → 主线前置满足，无需 prepare_required。

## 需求分析

- 目标缺陷：`boltons/fileutils.py::rotate_file` 轮转后 `os.remove(kept_names[-1])` 删除窗口内最老一代，实测 keep=5 仅剩 4 代、keep=1 无备份、稀疏场景下 .3 被误删。
- 修复目标：移除该错误删除，保留 keep<1 校验与按存在性顺延逻辑；`.1` 为本次活动文件，窗口内保留 N 代，窗口外文件不被清理。
- 用户明确要求 CI / AB / CD，故 `ab_required=true`、`cd_required=true`，并生成对应 TODO 与验收门禁。

## 门禁自检

五项全部 passed（见 gate.json）：
1. requirements_complete：9 项需求覆盖全部意图。
2. acceptance_traceable：验收↔需求双向可追溯。
3. todos_traceable：TODO↔需求/验收可追溯，参数绑定完整。
4. dependencies_valid：依赖顺序可执行、无环。
5. policy_preserved：范围/禁止/AB·CD 来源约束完整保留。

## 动作

- 无已有计划产物 → 首次创建（plan_action=created）。
- invalidated_nodes 为空（首次创建，不存在被作废的后续证据）。
