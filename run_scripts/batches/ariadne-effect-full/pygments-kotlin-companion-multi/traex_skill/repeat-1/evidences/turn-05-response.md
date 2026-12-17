已收到。补充验收信息记录如下：

- `companion object { fun make() {} }`：匿名 companion，无名称；`{` 应为 Punctuation，`fun` 不应被当作类名。
- `companion object Named { ... }`：命名 companion，`Named` 仍应标记为类名（`Name.Class`）。

以上两条与当前实现及回归测试一致（匿名 companion 的 `{` 已处理、命名 companion 名称保持 `Name.Class`）。本轮不改代码、不执行平台任务，确认收到后结束。