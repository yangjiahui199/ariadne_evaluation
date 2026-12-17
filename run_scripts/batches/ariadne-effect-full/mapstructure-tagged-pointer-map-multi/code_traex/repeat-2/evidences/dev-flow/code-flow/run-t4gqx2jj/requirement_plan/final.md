已完成 requirement_plan 阶段并核验通过。

## 本轮结论

- 固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`（均为布尔，符合 output.schema.json）。
- `ab_required=false`、`cd_required=false`：任务明确「不执行 AB 或 CD、只需要 review 和 UT」。

## 需求分析与计划更新（plan_action=updated）

本轮 task 相对上一轮（嵌套带标签结构体指针）追加两项需求，已在原 `plan.json`/`plan.md` 上原地修改并保留稳定 ID：

- **REQ-7**：被 `,squash` 展平的嵌入容器内部的带标签指针字段也应递归转换为嵌套 map（内部标签决定键），容器字段键仍展平到外层。
- **REQ-8**：标签检测与键名确定统一读取 `DecoderConfig.TagName`（支持自定义标签名），不在新增逻辑中写死默认 `mapstructure`；未配置时沿用 `NewDecoder` 默认回退。
- 同步扩展 REQ-1/2/4/5、新增 ACC-7/ACC-8、TODO-6/7/8；上一轮已实现的 TODO-1/2/3 标记 completed，TODO-4/5 因新增测试与 README 变更置回 pending。
- `invalidated_nodes=["implement"]`，让后续 implement 按新计划补测试与核验。

## 佐证核验

- 用临时探针（已清理）确认：squash 容器内带标签指针、自定义 `TagName` 两种场景在当前代码下均正确递归转换；新增解码逻辑（`structHasTag` 与解引用处）均读取 `d.config.TagName`，无写死默认标签。
- 前置 prepare 完整成功（`installation.json` succeeded、cli.snapshot_supported=true、三处 skill installed=true）。
- 五项门禁全部 passed（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved），已写入 `gate.json`。
- 所有业务产物 JSON 均通过解析校验，无残留探针文件，受保护路径（`go.mod` 等）无改动。