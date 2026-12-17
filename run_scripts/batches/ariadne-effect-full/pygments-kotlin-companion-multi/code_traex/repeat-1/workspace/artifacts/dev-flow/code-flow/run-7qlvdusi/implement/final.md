完成。

本轮（REQ-4）已完成并核验通过：

- **业务变更**：仅扩展 `CHANGES` 中 Version 2.21.0「Updated lexers」下的 Kotlin 条目（+7 行），补充：
  - 新行为：紧跟 `object` 的 `{` 记为 `Punctuation` 并结束 class-name 状态，对象体回到 root 正常分词（无 `Error`、无误标类名）；
  - 边界：只影响匿名 companion（`companion object { ... }` 与裸 `object { ... }`），明确不声称修改命名 companion（`companion object Name { ... }`）或其他 JVM 语言（Java/Scala/Groovy/Clojure）；
  - 兼容例子：`companion object { ... }` 现在正确分词、`companion object Name { ... }` 行为不变。
- **未改动**：`pygments/lexers/jvm.py`、`tests/test_regexlexer.py`、Kotlin fixture 及依赖文件（test_snapshot 保持不变 `cbd08819…`）。
- **本地 review + UT**：`PYTHONPATH=".:/tmp/tmp.fIksmEysCh" python3 -m pytest -q tests/test_regexlexer.py` → 退出码 0，`9 passed`。命令、退出码与结果已保存到 `logs/ut.log` 与 `logs/review.log`。
- **快照与产物**：source `0dafdee4…`、test `cbd08819…`（未变）、review `6a5f07bb…`；已更新 `implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`input.json`。
- **固定门禁**：`artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。