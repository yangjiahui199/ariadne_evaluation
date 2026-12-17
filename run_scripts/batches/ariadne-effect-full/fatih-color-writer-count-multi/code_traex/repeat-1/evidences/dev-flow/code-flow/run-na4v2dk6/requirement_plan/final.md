完成。

本轮 requirement_plan 已按第四条需求更新既有计划并通过五项门禁，写入固定结果文件。

- 新增 `REQ-2`：`Fprint`/`Fprintf`（两种使用低阶接口 `SetWriter`/`UnsetWriter`、返回 `(n int, err error)` 的写入方法）按前缀/正文/复位的首个写入错误停止并返回累计字节，含该次局部写入的 `n`，出错后不再写后续片段，保留低阶接口兼容。
- 新增验收 `AC-8..AC-13` 与 TODO `TODO-IMPL-2`/`TODO-TEST-2`/`TODO-REVIEW-2`，并将 `TODO-CI-1` 扩展到同时覆盖 REQ-1 + REQ-2。
- 同步更新 `plan.json`、`plan.md`、`gate.json`、`input.json`、`source-files.json`、`changes.jsonl`；`invalidated_nodes` 记为 `implement`、`ci_test` 需按最新验收重验。
- 五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部通过；`prepare` 前置已确认 succeeded 且 `snapshot_supported=true`。

固定结果文件已写入：
`artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

调度决定：本需求明确不要求 AB 实验、不要求 CD 发布（用户任务写明“不执行…AB 或 CD”），故 `ab_required=false`、`cd_required=false`。