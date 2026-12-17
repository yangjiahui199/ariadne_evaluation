完成。

本轮 task 为“补充验收信息”（三路比较兼容性约定），已作为后续验收信息记录到累计需求计划，未修改代码、未执行平台任务。

处理结果：
- 新增 `req-8` 及 `acc-15/16/17`：小于返回任意负值（不保证恰好 -1）、切片比较返回零时保持相对顺序、map 键仍须形成全序。
- 细化 `req-1/req-5` 与 `acc-1/acc-8` 的“负值”表述为“任意负值（不保证恰好 -1）”。
- constraints 增加 `comparison_convention`；核验现有实现（`out.Int() < 0`、`sort.SliceStable`、`mapSorter.checkSort`）已满足约定，故 `invalidated_nodes` 置空、无新增 TODO。
- 五项门禁全部通过（gate.json 已更新）。
- 已写入固定结果 `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`（AB/CD 需求均未要求，为 false）。

相关业务产物已同步更新：`input.json`、`plan.json`、`plan.md`、`gate.json`、`source-files.json`、`changes.jsonl`。