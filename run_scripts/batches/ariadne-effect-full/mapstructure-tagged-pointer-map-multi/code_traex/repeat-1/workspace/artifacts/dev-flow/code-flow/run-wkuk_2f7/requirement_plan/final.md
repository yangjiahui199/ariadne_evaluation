完成。

本阶段（requirement_plan）已执行并落盘：

- 将 task#3 的增量需求记录到 `plan.json`/`plan.md`：新增 `REQ-IMPL-007`（被 `,squash` 展平的嵌入容器中的带标签指针也递归转换）与 `REQ-IMPL-008`（按 `DecoderConfig.TagName` 判定/读键，不写死默认标签），并同步补充验收 `AC-008/009` 与 TODO `TODO-IMPL-004/005`。
- 现场核验：`decodeMapFromStruct` 与 `structHasTag` 已使用 `d.config.TagName`，squash 值/指针嵌入及自定义 TagName 场景实测均可递归成功，缺口为测试与 README 覆盖，故 `invalidated_nodes=["implement","ci_test"]`。
- 五项门禁全部通过，`gate.json` 已更新。
- AB/CD 决定：任务明确“不执行 AB 或 CD”，故 `ab_required=false`、`cd_required=false`。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```