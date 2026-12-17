完成。

本轮为 seq 7 文档更新（`req-cache-docs`），已按 implement 阶段要求完成并核验：

**变更内容**（仅用户可见说明，未改缓存行为或测试断言）
- `jmespath/parser.py`：为 `Parser.parse` 新增 docstring，写明有界 FIFO（`_MAX_SIZE=512`）、命中复用同一对象且不改变淘汰顺序（非 LRU、命中不提升优先级）、容量满仅淘汰最早一项、淘汰失败（键已删除/迭代变更/缓存已空）直接返回已解析结果且不写缓存（不撑大、竞态不传播），并给出命中身份保留 / `purge()` 重新累积 / 正常表达式与语法错误契约不变的兼容例子。
- `CHANGELOG.rst`：扩展 1.0.1 缓存条目，明确 FIFO 命中不提升优先级、淘汰失败返回结果且缓存不超过 `_MAX_SIZE`。

**本地 review 与测试**
- review manifest 比对（seq6→seq7）：仅 `CHANGELOG.rst`、`jmespath/parser.py` 变化，无新增/删除文件。
- `python3 -m unittest tests.test_parser tests.test_search` → 退出码 0，`Ran 57 tests ... OK (skipped=1)`。

**产物落盘**
- `result.json` → `{"conclusion": "succeeded"}`
- `source.json`（新快照）、`implementation.json`、`gate.json`、`changes.jsonl`（追加 seq 7）、`input.json`、`changes.diff` 均已更新；日志保存了 UT 输出/退出码、seq7 三组快照原始响应与 review 记录。