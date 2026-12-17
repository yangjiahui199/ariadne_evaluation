完成

本轮已作为 `dev_flow/requirement_plan` 阶段执行完毕，并把门禁结果落盘到固定文件 `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`。

处理摘要：
- 判定为「修改」：在现有累计计划 `semver-index-protocol` 上追加 task#7（更新用户可见说明），未重建计划、未改动既有需求/验收/TODO 的稳定 ID。
- 新增 REQ-7（文档更新）、AC-17（三类说明与兼容例子 + 只改文档不改变功能 + 指定 pytest 命令退出码 0）、TODO-9（落地文档并 review+UT）、C-7（仅文档、示例与实际行为一致、不放宽负索引限制）。
- 保留 REQ-1..REQ-6、AC-1..AC-16、TODO-1..TODO-8、C-1..C-6；`invalidated_nodes` 设为 `["implement", "ci_test"]`。
- 五项门禁全部 passed，并同步更新 `plan.json`、`plan.md`、`input.json`、`source-files.json`、`changes.jsonl`、`gate.json` 与日志。

AB/CD 调度决定：`ab_required=false`、`cd_required=false`（任务明确不执行 AB/CD）。实际文档修改与隔离 pytest 执行留给后续 implement/ci_test 阶段。