完成。

requirement_plan 阶段已执行并核验通过，固定门禁结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

要点：

- **前置确认**：`prepare/installation.json` 为 succeeded，cli installed=true、snapshot_supported=true，三处 skill installed=true，无需 prepare_required。
- **计划判定**：无既有 plan.json，属首次创建（`plan_action=created`）。
- **需求落盘**：修复 `mapstructure.go` 的 `decodeMapFromStruct` 路径——带 tag 的指针结构体字段（`*Basic` 等）应递归展开为嵌套 map 并保留内部键名，而非写入原始指针；约束仅改 `mapstructure.go`（struct→map 路径）/`mapstructure_test.go`/`README.md`，不引入依赖、不改变反向解码规则。
- **调度决定**：任务未要求 AB 实验或 CD 发布，故 `ab_required=false`、`cd_required=false`。
- **业务产物**：已写 `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`（五项门禁全部 passed）、`logs/analysis.md`、`changes.jsonl`。
- 未修改任何代码、未启动外部任务。