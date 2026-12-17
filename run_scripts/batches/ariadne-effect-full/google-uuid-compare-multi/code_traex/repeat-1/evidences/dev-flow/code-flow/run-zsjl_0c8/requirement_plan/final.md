完成。

本轮 `requirement_plan` 已更新既有计划并核验通过，固定结果已落盘：

- `artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

关键处理：最新任务把接口形式明确为**包级函数 `Compare(a, b UUID) int`**（逐字节字典序，-1/0/+1），与既有计划里「方法 `Compare(other UUID) int`」示例及当前 `util.go` 中已实现的方法形式不一致，故判定为 `updated`：

- REQ-1 收敛为包级函数；新增 REQ-2（本地 review + `go test -count=1 ./...` 并保存命令/退出码/结果）。
- AC-1 更新、新增 AC-5；TODO-1/2/3 更新为包级形式，新增 TODO-4（verify）。
- 新增约束 C-4（本轮仅 review + UT，不执行模拟编译/部署/功能测试/AB/CD）。
- `invalidated_nodes = ["implement", "ci_test"]`，`ab_required=false`、`cd_required=false`。

五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 `passed`，业务产物（plan.json、plan.md、gate.json、changes.jsonl、source-files.json、input.json、logs/analysis.log）已同步更新，JSON 均校验通过。