完成。

requirement_plan 阶段已按本次任务「新增本需求的自动化回归」执行完毕：

- **前置确认**：`artifacts/dev-flow/prepare/installation.json` 为 `succeeded`，CLI 可运行、`snapshot_supported=true`、三处 skill 均已安装，前置满足，无需补 prepare。
- **计划关系判断**：既有 `plan.json` 已含 REQ-1/2/3（双无表头、多列顺序、输入不可变、不兼容输入四类回归的核心语义均已覆盖），本轮新增的是「回归可发现可运行 + 测试纪律 + 保存执行证据」，判定为 `updated`，在原计划上增量修改，保留 `plan_id` 与未受影响内容。
- **落盘产物**：
  - `plan.json` / `plan.md`：新增 REQ-4、AC-16/AC-17、TODO-TEST-4、约束 C-5，保留稳定 ID。
  - `input.json`（本次 task）、`source-files.json`（追加本轮核对记录）、`changes.jsonl`、`gate.json`（五项门禁全过）、`logs/analysis.md` 均已更新。
- **调度决定**：任务明确「不执行模拟编译、部署、功能测试、AB 或 CD」，故 `ab_required=false`、`cd_required=false`。
- **固定结果**：已写入 `artifacts/dev-flow/requirement-plans/result.json` 为 `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`，并通过校验。

按本阶段职责，我只做需求计划与五项门禁，不实现代码、不运行 pytest——四类回归的实际执行与保存命令/退出码/结果由下游 implement/ci_test 阶段继续。