完成。

本阶段 `dev_flow/requirement_plan` 已执行并核验通过，固定门禁文件已写入：

`artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": true, "cd_required": true}`

**要点说明：**

- 前置已确认：`prepare/installation.json` 成功，`cli.snapshot_supported=true`、三处 skill `installed=true`。
- 这是首次创建计划（`plan_action=created`），无既有 plan.json。
- 已实证定位缺陷：`src/platformdirs/unix.py` 中 `_get_user_dirs_folder` 在匹配前先剥掉 LF/CRLF，使尾部反斜杠“紧跟换行”与“反斜杠直接到文件末尾”无法区分，导致 `$HOME/Docs\`+LF/CRLF 及 `/srv/Docs\`+LF 错误地把反斜杠留在返回路径中；现有用例 `unquoted-backslash-newline-ends-file` 当前失败。
- 计划包含 8 条需求、12 条验收、4 个 TODO（implement → ci → ab → cd，cd 同时依赖 ci 与 ab），并记录修改范围（生产仅 `src/platformdirs/unix.py`，测试仅 `tests/test_unix.py`）、受保护路径、本地验证命令、CI/AB/CD 参数。
- 五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 `passed`，写入 `gate.json`。

**调度决定：** 任务明确要求 AB 实验与 CD 发布，故 `ab_required=true`、`cd_required=true`。

详细业务产物已落盘至 `artifacts/dev-flow/requirement-plans/`（`plan.json`、`plan.md`、`input.json`、`gate.json`、`source-files.json`、`changes.jsonl`、`logs/analysis.log`）。