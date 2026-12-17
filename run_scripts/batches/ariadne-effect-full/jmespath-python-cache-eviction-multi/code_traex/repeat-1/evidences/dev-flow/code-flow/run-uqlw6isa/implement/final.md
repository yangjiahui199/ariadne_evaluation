完成。

已按 `dev_flow/implement` 阶段完成本轮任务，并将固定结果写入 `artifacts/dev-flow/implementations/result.json`（`{"conclusion": "succeeded"}`）。

**实现内容**（仅允许范围内：`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`）：

- `jmespath/parser.py`
  - `parse` 改为**满容量时先淘汰后写入**：`_free_cache_entries()` 返回 `False`（检测到竞态）时直接 `return parsed_result`，不再写回缓存。
  - `_free_cache_entries` 用 `try/except` 捕获 `StopIteration`（缓存已空）与 `RuntimeError`（迭代期间变更），对 `pop(oldest_key, None)` 返回 `None`（键已被删除）返回 `False`；三类竞态均不抛异常、不传播、不写回缓存。
  - 保留 FIFO 单条淘汰、`_MAX_SIZE=512`、命中不调整顺序语义；删除已无引用的 `import random`。
- `tests/test_parser.py`：新增 4 项竞态回归（空缓存 / 键已删除 / 迭代变更 / 竞态不写缓存），保留 3 项 FIFO 回归。
- `CHANGELOG.rst`：记录竞态语义。

**本地 review 与 UT**：

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：`0`，结果：`Ran 54 tests in 0.117s` / `OK (skipped=1)`
- `TestParserCaching` 10 项全通过；`test_thread_safety_of_cache` 连续 5 次均 OK。
- review 清单比对（相对 baseline）：仅 `CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py` 三个文件 changed，无新增/删除，符合 `cstr-scope`。

快照已记录：source `d50237c8…`、test `939bfb6f…`、review `1c59177b…`，业务产物（`implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`logs/`）均已更新。按任务要求，仅做 review 与 UT，未执行编译、部署、功能测试、AB 或 CD。