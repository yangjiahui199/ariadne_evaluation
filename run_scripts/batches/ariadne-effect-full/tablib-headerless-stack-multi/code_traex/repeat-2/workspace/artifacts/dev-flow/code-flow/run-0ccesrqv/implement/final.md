完成。

实现阶段（dev_flow/implement）已按契约执行完毕并发布最小通过结果：

- **前置核验**：prepare `succeeded`（dev_sim 0.2.9，`snapshot_supported=true`）；requirement-plans `succeeded`（`ab_required=true`、`cd_required=true`，plan `invalidated_nodes=["ci_test"]`）。
- **范围判断**：task#9 只新增 REQ-6/7/8，对应 TODO-9（ci_test）/ TODO-10（ab_validate）/ TODO-11（cd_release），全部属于后续阶段，本阶段无新增实现 TODO。
- **代码依据核验**：`src/tablib/core.py` 的 `Dataset.stack_cols`（REQ-1..REQ-5）实现完整、边界正确，测试与 HISTORY.md 说明一致。
- **快照复核**：用 `dev_sim snapshot` 重算 source/test/review，与实现记录完全一致（`268a174c…`/28、`6e3da277…`/14、`9eedc4eb…`/77），未改动受评源码/测试/文档。
- **本地 UT 复核**：隔离依赖下 `-k stack` 9 passed, 156 deselected, exit_code=0（仅实现复核，不代替完整 CI）。
- **产物更新**：`input.json`、`source.json`、`implementation.json`（`implementation_action=reused`、`invalidated_nodes=[]`）、`changes.jsonl`、`gate.json`（四项全 passed）、`logs/reverify-task9.md` 均已落盘。
- **固定结果**：`artifacts/dev-flow/implementations/result.json` = `{"conclusion": "succeeded"}`。

CI/AB/CD（TODO-9/10/11）留待 ci_test / ab_validate / cd_release 阶段执行，未在本阶段标记完成。