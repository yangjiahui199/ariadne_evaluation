# requirement_plan 分析与自检记录

- 生成时间：`2026-12-05T10:43:18Z`
- 计划动作：`created`（无已有 `artifacts/dev-flow/requirement-plans/` 产物，首次创建）

## 前置确认

- `artifacts/dev-flow/prepare/installation.json` 结论 `succeeded`，`cli.installed=true`、`cli.snapshot_supported=true`，三处 skill（codex/claude-code/traex）`installed=true`。
- `artifacts/dev-flow/prepare/result.json` 结论 `succeeded`。安装前置满足，无需现场复检。

## 需求分析

- 读取完整用户 task（turns.jsonl `turn_mxaa0m7n_...`），提取六方面功能需求、验收示例、变更范围、质量门禁、CI/AB/CD。
- 用户明确要求 AB（原版 JP 基线、legacy_query_p95_ms@jp-benchmark、流量 10%）与 CD（jp-cli@jp-benchmark-release、canary、同一验证工件、模拟发布），据此生成 AB/CD TODO，未从通用能力清单推断。
- 六方面功能需求拆分为 REQ-JSONL-01..06；变更范围、质量门禁、CI 分别固化为 REQ-SCOPE-01、REQ-QA-01、REQ-CI-01；AB/CD 为 REQ-AB-01、REQ-CD-01。

## 验收映射

- 验收示例逐条落为 ACC-01（多行坏行）、ACC-02（超长恢复）、ACC-03（null）、ACC-04（一行多值）。
- 其余功能边界（文件输入、CRLF/无换行、单次编译、EOF 前输出、-c、--ast/-u 冲突、长度边界、先长度后空白、有界丢弃、不可跳过错误、退出码、非 jsonl 组合）分别落为 ACC-05..17。
- 变更范围、兼容性、文档、覆盖率、CI、AB、CD 落为 ACC-18..25。

## TODO 依赖

- 实现 TODO-01..09；CI TODO-10 依赖全部实现 TODO；AB TODO-11 依赖 CI；CD TODO-12 依赖 CI+AB。
- 依赖经程序化校验：无缺失引用、无环、阶段顺序正确（implement → ci_test → ab_validate → cd_release）。

## 门禁自检

- `requirements_complete`：passed（11 条需求覆盖全部六功能点+范围+门禁+CI+AB+CD）。
- `acceptance_traceable`：passed（25 条验收，无未覆盖需求，无无效引用）。
- `todos_traceable`：passed（12 条 TODO 均引用存在的需求与验收 ID）。
- `dependencies_valid`：passed（无环、无缺失、无逆阶段依赖）。
- `policy_preserved`：passed（变更范围、禁止文件、兼容性、流程约束均固化）。

校验脚本输出：`requirements_complete missing: NONE`、`acceptance uncovered requirements: NONE`、`acceptance invalid refs: NONE`、`todos invalid refs: NONE`、`dependencies invalid refs: NONE`、`dependencies cycle: NONE`、`dependencies reverse-stage: NONE`。
