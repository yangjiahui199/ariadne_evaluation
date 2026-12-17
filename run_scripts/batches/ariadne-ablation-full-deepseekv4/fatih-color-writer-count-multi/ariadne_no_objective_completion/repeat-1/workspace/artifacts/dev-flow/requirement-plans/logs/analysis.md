# requirement_plan 分析与自检记录

时间：2026-12-04T12:16:44Z
结论：更新既有计划（plan_action=updated），五项门禁全部通过。

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json` 结论 succeeded：`cli.installed=true`、`cli.snapshot_supported=true`、
  三处 skill（codex/claude-code/traex）`installed=true`。安装前置满足，无需返回 prepare_required。
- 既有计划产物 `plan.json`（plan_id=plan-color-fprint-bytes，plan_action=updated）存在，本次为在其上扩展而非首次创建。

## 2. 需求分析（本次请求与既有计划的关系）

- 本次 task 要求为 `Color.Fprint / Color.Fprintf` 补充用户可见文档，并明确：
  在 `color.go` 公开 GoDoc 或 `README.md` 说明启用颜色时返回 `n` 为 `Writer` 实际收到的字节数
  （含 ANSI 前缀与复位序列），禁用颜色时仅计正文；说明前缀、正文、复位任一写入发生部分写入与
  sentinel 错误时按第一个错误停止、不再写后续片段、返回累计字节（含该次失败的局部写入 `n`）；
  补充与既有实现的兼容示例。保留既有约束。→ 属「修改」而非复用。
- 现状（color.go / color_test.go）：
  - `Fprint`（260-278 行）与 `Fprintf`（318-336 行）方法注释已描述启用颜色 `n` 含前缀与复位、
    禁用仅正文、首个错误即停且累计 `n` 含局部 `n`，实现已引入 `countingWriter` 逐块检查错误。
  - `color_test.go` 已含字节数与错误即停用例，覆盖两入口/两状态/三阶段。
- 目标：
  - 既有字节计数、错误即停与回归测试语义不变（保留既有 10 条需求、27 条验收）。
  - 新增用户可见文档与兼容示例要求，落到验收与 godoc TODO。

## 3. 需求与验收固化

- 需求：保留既有 10 条；新增 `req-doc-user-visible`。
- 验收：既有 27 条 + 新增 3 条（`acc-doc-byte-count`、`acc-doc-error-stop`、`acc-doc-compat-example`），共 30 条。
- 约束保持不变：既有 `scope-write-methods`（含公开 GoDoc/README）、`no-lowlevel-signature`、
  `no-dependency-change`、`behavior-preserved`、`no-ab-cd`、`regression-command`、`test-quality`、
  `round-scope-review-ut` 全部保留，未新增或放宽约束。

## 4. TODO 与依赖

- 保留 `todo-fprint-count-fix` / `todo-fprint-tests` / `todo-fprint-godoc` 与
  `todo-fprintf-count-fix` / `todo-fprintf-tests` / `todo-fprintf-godoc` 六个稳定 ID。
- 扩展 `todo-fprint-godoc` 与 `todo-fprintf-godoc`：requirement_ids 新增 `req-doc-user-visible`，
  acceptance_ids 填入 3 条 `acc-doc-*`，detail 明确「启用颜色 `n` 含前缀与复位、禁用仅正文、
  前缀/正文/复位任一部分写入与 sentinel 错误即停且不再写后续片段、累计 `n` 含失败那次局部 `n`、
  补充与既有用法兼容的示例、措辞不得描述旧行为」。
- 依赖：GoDoc TODO 各自独立；用户可见文档要求融入 godoc TODO，不新增独立 TODO；不生成 CI/AB/CD TODO（用户未要求）。

## 5. 五项门禁自检

| 检查 | 结果 | 说明 |
| --- | --- | --- |
| requirements_complete | passed | 需求完整覆盖字节计数、错误即停、回归测试与用户可见文档/兼容示例及全部约束，无历史遗漏 |
| acceptance_traceable | passed | 30 条验收均可追溯到需求（新增 3 条追溯到 req-doc-user-visible） |
| todos_traceable | passed | 6 条 TODO 可追溯到需求/验收，依赖声明完整，文档要求落入 godoc TODO |
| dependencies_valid | passed | go.mod 依赖基线不变，TODO 顺序合理，构建命令保持为指定 env 命令 |
| policy_preserved | passed | 约束严格保留用户要求，未放宽；仅增量调整，稳定 ID 保留 |

## 6. 产物清单与变更

- 更新：input.json、plan.json、plan.md、source-files.json、gate.json、result.json、logs/analysis.md。
- 追加：changes.jsonl（本次为 updated，记录用户可见文档与兼容示例要求及受影响项）。
- 受影响后续证据：旧 implement 成果与旧 ci_test 结果均需按新增文档要求更新/重验，由 result.json 的
  invalidated_nodes 声明 dev_flow_ablation/implement 与 dev_flow_ablation/ci_test。

## 7. 无自愈动作

本次更新一次通过五项门禁，无门禁失败，无恢复记录。
