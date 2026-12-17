完成。

本轮 implement 阶段已完成 REQ-3（保留命名 companion 的已有行为）：

- **核验**：现有 `jvm.py` 的 `'class'` 状态已满足命名 companion 需求（`Factory` → `Name.Class`，大括号 → `Punctuation`，无 `Error`，token 可精确重建源文本），无需改动 `jvm.py`。
- **TODO-7**：`tests/test_regexlexer.py` 新增 `test_kotlin_named_companion_object` 与 `test_kotlin_named_companion_object_nested_in_class` 两个回归测试。
- **TODO-8**：`tests/examplefiles/kotlin/example.kt` 新增 `CountryService { companion object Factory { ... } }`（保留匿名 companion 示例），并用 `--update-goldens` 重建黄金输出。
- **review**：review 基线对比 0 新增 / 0 删除 / 5 个允许文件变化，全部在允许范围内。
- **UT**：`PYTHONPATH=".:/tmp/tmp.wK8fzSwHHU" python3 -m pytest -q tests/test_regexlexer.py` → `9 passed`，退出码 0；黄金对比 `1 passed`。

产物已落盘（`implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、日志），三项快照稳定一致（source=`e8673a6b…`、test=`cbd08819…`、review=`db55d6a3…`），固定结果文件已写入 `{"conclusion": "succeeded"}`。