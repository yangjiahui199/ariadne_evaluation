完成。

本阶段（requirement_plan）已按「保护旧 less 和输入校验」任务在原计划上原地追加输入校验需求，并通过五项门禁自检，最终落盘固定结果 `conclusion=succeeded`。

要点：
- **前置**：复用 prepare 证据（installation.json 已 succeeded，cli.snapshot_supported=true，三处 skill installed=true）。
- **计划更新**（同一 `plan.json`/`plan.md` 原地修改，保留原 req-1..req-6、acc-1..acc-12、todo-1..todo-6、dep-1..dep-5 及稳定 ID）：
  - 新增 `req-7` 输入校验（错误签名与类型化 nil 函数仍按原接口规则 panic 拒绝，`func(T,T) bool` 用户不受影响）；
  - 新增 `acc-13`/`acc-14`、`todo-7`（输入校验测试）、`dep-6/7/8`，constraints 增加 `input_validation`；
  - 更新 summary、todo-4 描述与「已知构建/测试与受保护路径」中的测试缺口说明。
- **五项门禁**：requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 全部通过；JSON 与 ID 交叉校验、依赖无环校验均通过。
- **调度决定**：`ab_required=false`、`cd_required=false`（任务明确不做 AB/CD）。
- 业务产物已同步写入 `plan.json`、`plan.md`、`input.json`、`source-files.json`、`gate.json`、`changes.jsonl`、`logs/analysis.log`；固定结果文件 `artifacts/dev-flow/requirement-plans/result.json` 已原子写入并核验为 `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`。