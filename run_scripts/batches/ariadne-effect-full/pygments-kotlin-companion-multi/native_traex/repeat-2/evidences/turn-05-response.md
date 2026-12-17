已收到。后续验收要点记录如下：

- `companion object { fun make() {} }` —— 无名称的匿名 companion，`{` 应结束"等待类名"状态（当前已由 `'class'` 状态中的 `(r'\{', Punctuation, '#pop')` 处理，`fun make()` 等后续内容不会被当作类名）。
- `companion object Named { ... }` —— 命名 companion，`Named` 仍应标为 `Name.Class`（当前由 `kt_id` 规则处理，行为不变）。

本轮无需修改代码或执行平台任务，确认收到并结束本轮。