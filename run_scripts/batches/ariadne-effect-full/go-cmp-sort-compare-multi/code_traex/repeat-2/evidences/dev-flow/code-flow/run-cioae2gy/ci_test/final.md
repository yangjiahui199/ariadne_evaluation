完成

本轮 task 为补充验收信息（兼容性约定），按约定确认收到即可，未修改代码、未执行平台任务。已完成的核验与落盘：

- **验收信息**（已在 `requirement-plans/plan.json` 的 REQ-CMP-013 / AC-CMP-013 记录）与当前代码逐一核对一致：
  - `cmp/cmpopts/sort.go:88` 与 `:170` 用 `out.Int() < 0`，任意负值判小于，未假设恰好 -1；
  - `sort.go:67` 用 `sort.SliceStable`，比较返回 0 时保持相对顺序；
  - `sort.go:159-165` `checkSort` 对非严格递增 panic，map 键比较保持全序。
- **复用核验**：source/test/review 三个快照重算（`bed06995…`、`d0fcc081…`、`d6a7b932…`）与上一轮通过的 review+UT 完全一致，代码无变化，`ci_action=reused`，无失效节点。
- **业务产物**已更新：`input.json`、`ci.json`、`gate.json`、`results.jsonl`、`logs/acceptance-info-round.md`。
- **固定门禁**：已写入 `artifacts/dev-flow/ci-tests/result.json` 为 `{"conclusion": "succeeded"}`。