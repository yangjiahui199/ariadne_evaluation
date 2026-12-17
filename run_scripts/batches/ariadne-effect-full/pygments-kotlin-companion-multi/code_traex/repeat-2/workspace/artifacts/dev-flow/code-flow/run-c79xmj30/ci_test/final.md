已完成。

本轮 task 为「补充验收信息」（`companion object { fun make() {} }` 无名称；`companion object Named { ... }` 的 `Named` 仍标为 `Name.Class`），明确要求不修改代码、不执行平台任务，确认收到后结束。

我按 ci_test 阶段约定完成了核验与落盘：

- 只读重算三组快照，与既有 CI 记录完全一致（源码 `d4c549fe…`、测试 `7e08a22e…`、审查 `0bcb276f…`），确认自 CI 通过后代码/测试无变化。
- 直接加载当前 `KotlinLexer` 核验两条补充验收信息：AC-12 `{`→Punctuation、`fun`→Keyword.Declaration、`make`→Name.Function、无 Error；AC-13 `Named`→Name.Class、无 Error。
- 既有 review + UT（attempt 0003，9 passed，退出码 0）仍有效，compile/deploy/functional_test 按任务要求为 `not_run`。
- 更新了业务产物：`input.json`、`ci.json`（ci_action=reused、reuse_verified 证据）、`gate.json`、追加 `results.jsonl`，并保存核验日志 `logs/reuse-supplementary-acceptance.log`。

固定结果文件已写入 `artifacts/dev-flow/ci-tests/result.json`：`{"conclusion": "succeeded"}`。