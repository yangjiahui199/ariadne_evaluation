完成。

已执行 `dev_flow/requirement_plan` 阶段，将既有「首条背景记录」计划升级为「实际实现 + 仅 review 与 UT 验证」的需求计划，并核验通过后发布固定结果。

- 前置核验：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，CLI 与三处 skill installed=true，snapshot_supported=true，无需 prepare_required。
- 计划动作：`updated`（在原 plan.json 上保留稳定 ID 追加/修订，不另起计划）。
  - 保留 REQ-1（`{` 结束头部状态并作为 Punctuation）、REQ-2（改动范围约束）；新增 REQ-3（隔离依赖 + 指定 pytest UT 命令 + 保存命令/退出码/结果，排除模拟编译/部署/功能测试/AB/CD）。
  - 修订 AC-5 为任务指定命令 `PYTHONPATH=".":$test_deps python3 -m pytest -q tests/test_regexlexer.py`；新增 AC-6、TODO-4、DEP-3/DEP-4。
- 五项门禁 `requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved` 全部 passed（见 gate.json）。
- 调度决定：`ab_required=false`、`cd_required=false`（任务明确要求不执行 AB 或 CD）。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

本阶段仅产出需求计划与门禁证据，未修改业务代码、未启动外部任务。