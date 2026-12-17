完成。

requirement_plan 阶段已执行并核验通过：

- **计划更新**（`plan_action: updated`）：在 task#1 对接背景之上，task#2 追加了实际实现需求与验证要求。
  - 新增 `REQ-IMPL-005`：struct→map 解码时，非 nil 且指向类型内含配置标签的结构体指针递归转为嵌套 map，内部标签决定键名。
  - 新增 `REQ-VERIFY-006`：本地 review + `go test -count=1 ./...`，仅 review/UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。
  - 停用已被取代的 `REQ-ACTION-004`（首条只记录背景），保留背景/范围/策略约束。
  - 生成实现 TODO（mapstructure.go / mapstructure_test.go / README.md）与 ci_test TODO，均带需求映射。
  - `invalidated_nodes: ["implement", "ci_test"]`（旧 reused/无 diff 实现与 noop CI 证据失效）。

- **五项门禁全部通过**：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。

- **调度决定**：`ab_required=false`、`cd_required=false`（task 明确不执行 AB/CD）。

- **固定结果已落盘**：`artifacts/dev-flow/requirement-plans/result.json` 写入 `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`。

本阶段仅完成需求规划；代码实现与 review/UT 属于后续 implement / ci_test 阶段，本阶段未改动业务代码。