完成。

本轮 requirement_plan 阶段已执行并核验通过：

- **前置核验**：`artifacts/dev-flow/prepare/installation.json` 结论为 `succeeded`，CLI 与三处 skill 均 `installed=true`、`cli.snapshot_supported=true`，前置满足。
- **需求调整**：本次任务把既有 `req-writer-n-count` 的计数语义细化扩展到 `Color.Fprintf` —— 复杂格式与 UTF-8 内容按字节计、不按字符/符文数，并保留格式化内容。在原 `plan.json`/`plan.md` 上追加 `req-fprintf-byte-count`、三个新验收点（复杂格式、UTF-8 字节、输出保留）与 `todo-fprintf-bytes-tests`，`todo-review-ut-verify` 依赖扩展；既有稳定 ID 与未受影响内容均保留。
- **五项门禁**：requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 全部 `passed`（见 `gate.json`）。
- **失效范围**：`invalidated_nodes=["implement", "ci_test"]`，并已追加到 `changes.jsonl`。
- **调度决定**：`ab_required=false`、`cd_required=false`（任务明确仅 review 与 UT，不做 AB/CD）。

已写入固定结果文件 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```