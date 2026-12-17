完成。

已执行 `dev_flow/requirement_plan` 阶段并核验通过，固定门禁文件已落盘：

- `artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

本轮是第二条具体实施请求（首条为背景），在原计划上做 `updated`：

- **需求**：REQ-1 细化——以 `Color.Fprint` 为首，`Fprint`/`Print`/`Fprintf`/`Printf` 启用时 `n` = 前缀+正文+复位字节，禁用时只计正文；范围、依赖、签名约束保持不变。
- **TODO**：新增 `TODO-REVIEW-1`（本地 review）；`TODO-CI-1` 改为精确 UT 命令 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，限定 review+UT-only。
- **约束**：新增 `ci_scope=review_and_unit_test_only`，不执行模拟编译/部署/功能测试、不执行 AB/CD。
- **五项门禁**全部通过（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。
- **调度决定**：`ab_required=false`、`cd_required=false`（任务明确未要求 AB/CD）。

业务产物已同步更新：`input.json`、`plan.json`、`plan.md`、`gate.json`、`source-files.json`、`changes.jsonl`、`logs/analysis.log`。