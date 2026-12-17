requirement_plan 阶段已完成并核验通过。

结果已写入固定门禁文件 `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

本轮执行要点：

- **判定为「修改」**（`plan_action=updated`）：在既有 REQ-1~REQ-8 基础上追加三条需求——REQ-9 保留叶值（时间/标量指针/无标签叶结构不得解引用展开）、REQ-10 nil 指针不 panic（含 `,squash` 展平的 nil 嵌入指针）、REQ-11 反向 map→struct 解码规则不变；对应新增 ACC-9/10/11 与 TODO-9/10/11，并同步扩展 REQ-1/2/4/5、ACC-4/5 及 TODO-4/5 依赖，约束新增 `preserve_leaf_values` 与 `nil_pointer_no_panic`。
- **五项门禁全部通过**（`gate.json`）：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved；已用脚本核验 ACC/TODO 与 REQ 一一对应、依赖无环。
- **前置确认**：`prepare/installation.json` conclusion=succeeded，cli.installed=true、snapshot_supported=true，无需 prepare_required。
- **代码现状核验**：`go test -count=1 ./...` 当前通过（exit 0）；现有 `structHasTag` 门控已保证 time.Time/标量指针/无标签叶结构不展开、新解引用逻辑已判空；唯一待实现修复点为 squash 分支 `mapstructure.go:947` 的 `v.Elem()` 未判空，nil 嵌入指针会 panic（对应 TODO-10）。
- **调度决定**：任务明确仅 review+UT、不做 AB/CD → `ab_required=false`、`cd_required=false`；`invalidated_nodes=["implement"]`。

业务主计划与记录已同步落盘（`plan.json`/`plan.md`/`input.json`/`source-files.json`/`changes.jsonl`/`logs/analysis.md`）。