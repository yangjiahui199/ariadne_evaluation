完成。

本阶段（`dev_flow/requirement_plan`）已执行并核验通过。

- 需求分析：本次任务由「仅记录背景」更新为「实际修复 + review/UT 验证」，在既有 `plan.json` 上原地修改（`plan_action=updated`），保留稳定 ID 与未受影响内容。
  - 核心需求 `req-writer-n-count`：`Fprint`/`Fprintf`/`Print`/`Printf` 返回的 `n` 计入 ANSI 前缀与复位真实字节（颜色禁用时只计正文）；`Fprintln`/`Println` 已满足、`Sprint*` 不受影响。
  - 新增验收点 `acc-review-ut-verification`、TODO `todo-review-ut-verify`（verify）与约束 `const-round-verify`（仅 review+UT，不 AB/CD/模拟编译/部署/功能测试，固定命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`）。
  - `invalidated_nodes=["implement"]`，因上一轮 implement 证据仅记录背景、未改代码。
- 五项门禁全部通过（`gate.json` conclusion=passed）。
- 调度决定：任务明确要求仅 review 与 UT，`ab_required=false`、`cd_required=false`。
- 固定结果文件已写入：`artifacts/dev-flow/requirement-plans/result.json`
  ```json
  {"conclusion": "succeeded", "ab_required": false, "cd_required": false}
  ```
- 业务产物同步落盘：`input.json`、`plan.json`、`plan.md`、`gate.json`、`source-files.json`、`changes.jsonl`（追加 plan_updated）、`logs/analysis.md`（追加更新记录）。

未改动任何代码，未运行其他 Node。