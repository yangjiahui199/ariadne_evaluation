完成。

本阶段（`dev_flow/requirement_plan`）已按当前任务更新既有计划 `reqplan-0001`（`updated`，保留稳定 ID），并核验通过五项门禁后原子发布成功结果。

本轮任务分析：在既有比较语义（REQ-1）、验证要求（REQ-2）、排序比较器契约（REQ-3）基础上，新增**自动化回归测试**要求，做了如下计划调整：
- 新增 **REQ-4**：为 `uuid.Compare(a, b UUID) int` 补充可由 `go test -count=1 ./...` 实际发现并运行的回归，覆盖相等、首个不同字节、尾部不同、反向、排序集成五类场景，且不跳过旧用例、不放宽断言、不用真实外部服务。
- 新增 **AC-11**（映射 REQ-4）、**TODO-6**（test，`depends_on TODO-1`，承接 AC-11/AC-2/AC-4/AC-6/AC-8）、约束 **C-6**（不 `t.Skip`、不放宽断言、不用真实外部服务）。
- `invalidated_nodes = ["implement", "ci_test"]`：需按新回归要求补测/重验。

五项门禁全部 `passed`（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved），prepare 前置（`installation.json` succeeded、`cli.snapshot_supported=true`、三处 skill installed）已复核满足。

调度决定：任务明确只需 review + UT，不执行 AB/CD，故 `ab_required=false`、`cd_required=false`。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```