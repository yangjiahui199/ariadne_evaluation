完成。

本阶段 `requirement_plan` 已按“保护旧 less 和输入校验”更新累计需求计划并核验通过：

- 判定为在原主计划 `plan.json` 上 **updated**（不是重建），保留既有稳定 ID 与已完成的 SortSlices/SortMaps 三路比较内容。
- 新增需求：`REQ-OLD-011`（SortSlices/SortMaps 同时接受 `func(T,T) bool` 旧 less 与 `func(T,T) int`，现有 bool 用户不受影响）、`REQ-VAL-012`（错误签名与类型化 nil 仍按原接口规则拒绝）；并调整 `REQ-SRT-004`/`REQ-SMP-008` 及对应验收 `AC-SRT-004`/`AC-SMP-008`，消除“不再接受 bool”的旧表述。
- TODO：将上一轮 `TODO-IMP-002`/`TODO-CI-002` 标记为 completed，新增 `TODO-IMP-003`（implement）与 `TODO-CI-003`（ci_test）及 `DEP-003`，`invalidated_nodes=["implement","ci_test"]`。
- 五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 passed，已写入 `gate.json` 与 `logs/requirement-plan.log`。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```