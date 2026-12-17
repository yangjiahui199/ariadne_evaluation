已收到。本轮验收信息已记录，不修改代码、不执行任务：

- `companion object { fun make() {} }` — 匿名 companion，无名称，`{` 为 Punctuation 并退出等待类名的状态（当前 jvm.py 修复与 `test_kotlin_anonymous_companion_object` 已覆盖）。
- `companion object Named { ... }` — 命名 companion，`Named` 仍标为 `Name.Class`（当前 `test_kotlin_named_companion_object_keeps_class_name` 已覆盖，名称 `Named` 与 `Factory` 等价，均为合法标识符）。

本轮结束。