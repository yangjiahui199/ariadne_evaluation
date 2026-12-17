完成。

`requirement_plan` 阶段已执行完毕并落盘固定结果 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

本阶段动作（在原 `requirement-plan-main` 计划上 `updated`，非重建）：

- 语义判断：上一轮仅“记录背景”，本轮 task 明确要求实现 → 在原计划上修改。
- 需求：保留 `REQ-BG-001`（背景）、`REQ-SC-002`（范围/依赖约束），停用 `REQ-TN-003`（仅记录背景），新增 `REQ-SRT-004/005/006/007`（三路比较 `func(T,T) int`、稳定顺序、不就地改输入、仅 review+UT）。
- 验收：对应新增 `AC-SRT-004…007`，可追溯。
- TODO：`TODO-IMP-001`（implement：扩展 SortSlices）、`TODO-CI-001`（ci_test：本地 review + `go test -count=1 ./...`），依赖 `DEP-001`。
- 调度决定：`ab_required=false`、`cd_required=false`（用户明确不做模拟编译/部署/功能测试/AB/CD）。
- 关键约束记录：`function.Less` 被 `SortMaps` 共用，`SortMaps` 不在本轮需求内、须保持 `func(T,T) bool` 行为不变；`go.mod` 仅必要时升 1.21、不加依赖。
- 五项门禁全部 `passed`，产物：`plan.json`、`plan.md`、`input.json`、`source-files.json`、`gate.json`、`changes.jsonl`（追加）、`logs/requirement-plan.log`（追加）均已更新，JSON 校验通过。

实际代码变更与 `go test -count=1 ./...` 属于后续 implement / ci_test 阶段，本阶段未执行。