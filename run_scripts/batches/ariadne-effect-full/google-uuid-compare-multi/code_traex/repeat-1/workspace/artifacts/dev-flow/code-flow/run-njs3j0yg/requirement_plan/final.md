已完成 `requirement_plan` 阶段。

本轮任务是对既有「包级 `Compare(a, b UUID) int`」需求的边界语义细化，我按更新（`updated`）方式在原计划 `reqplan-0001` 上调整，保留稳定 ID，未另建计划：

- **REQ-1** 语义细化为完整 16 字节无符号字典序：首个不同字节决定结果、末字节（第 16 字节）参与比较、字节无符号比较、非版本位/时间排序。
- **AC-2 / AC-4** 同步细化为边界语义与边界测试覆盖（含 `0x80 > 0x7f` 无符号比较）。
- **TODO-1 / TODO-2** 描述与完成标准同步更新，`invalidated_nodes = ["implement", "ci_test"]`。
- `ab_required=false`、`cd_required=false`（任务明确不执行 AB/CD）。

五项门禁全部通过并落盘：`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`（prepare 前置已核验满足）、`policy_preserved`。

已写入固定门禁文件 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

说明：`go test -count=1 ./...` 与本地 review 属于后续 `implement`/`ci_test` 阶段（已在计划中记为 REQ-2/TODO-4/AC-5），本阶段只负责需求分析与计划，未越权执行其他 Node。