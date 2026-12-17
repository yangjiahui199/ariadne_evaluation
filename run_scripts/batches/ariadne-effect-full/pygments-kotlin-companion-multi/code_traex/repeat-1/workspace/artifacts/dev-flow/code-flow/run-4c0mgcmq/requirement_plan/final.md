已完成 requirement_plan 阶段，固定结果已落盘。

本轮把新 task「验证后续样式和下一条声明」作为对既有计划（`kotlin-anonymous-companion-object`）的追加，在 `plan.json` 上原位更新：

- 新增 **REQ-2**：匿名 companion 与所在类结束后，下一条类声明的类名不被污染（Name.Class、无 Error）且源文本不丢失。
- 新增 **AC-7/8/9** 与 **TODO-5/6**（回归测试 + fixture 调整重排，均依赖 TODO-1），保留 REQ-1、AC-1..6、TODO-1..4 及约束不变。
- `invalidated_nodes = ["implement", "ci_test"]`。

前置核验：`prepare/installation.json` conclusion=succeeded、`cli.snapshot_supported=true`、三处 skill installed=true，无需 prepare_required。本地核验当前实现已满足 REQ-2 行为（多种结构后续类名均为 Name.Class、无 Error、tokens 逐字符重建一致），仅缺该场景的回归覆盖。

五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部通过，见 `gate.json`。

固定最小结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

AB/CD 均未要求，故为 false。