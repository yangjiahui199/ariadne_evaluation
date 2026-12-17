完成。

本轮任务为「补充验收信息」，只提供后续验收约定，不需要改代码或执行平台任务。已核验并落盘：

- 上游 `requirement-plans` 已处理本 task（新增 req-8/acc-15~17、`comparison_convention`，无新增 TODO，`invalidated_nodes` 为空）。
- 现有代码已满足三项约定：`sort.go` 的 `sliceSorter.less`/`mapSorter.less` 用 `out.Int()<0` 判定小于（任意负值，acc-15）；`SortSlices` 用 `sort.SliceStable`（acc-16）；`mapSorter.checkSort` 拒绝部分序、保证键全序（acc-17）。
- 重算三组快照与记录一致（source=59af5bbc / test=d835854 / review=a9cd498），无代码漂移；`ci-tests` 已以相同快照通过。
- 已更新 `input.json`、`implementation.json`（`implementation_action=reused`、`invalidated_nodes=[]`、新增 req-8 映射）、`gate.json`（四项门禁 passed）、`changes.jsonl` 与 `logs/implement.log`。
- 固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。