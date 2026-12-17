完成。

本轮 task 是“补充验收信息（兼容性约定）”，未要求代码修改或平台任务，因此在既有主计划 `plan.json`/`plan.md` 上以 `updated` 追加：

- 新增需求 `REQ-CMP-013`（兼容性约定：`func(T,T) int` 返回任意负值即小于、不保证恰好 -1；切片比较返回 0 保持相对顺序；map 键仍须形成全序）
- 新增验收 `AC-CMP-013`，交叉对应 REQ-SRT-004/005、REQ-SMP-008/009
- 不新增 TODO/依赖，既有 TODO-IMP-003/TODO-CI-003 保持 pending 不动
- 五项门禁全部 passed，已更新 `gate.json`、`input.json`、`changes.jsonl`、`logs/requirement-plan.log`

调度决定：本次未要求 AB 实验或 CD 发布，`ab_required=false`、`cd_required=false`。

固定结果文件已写入：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```