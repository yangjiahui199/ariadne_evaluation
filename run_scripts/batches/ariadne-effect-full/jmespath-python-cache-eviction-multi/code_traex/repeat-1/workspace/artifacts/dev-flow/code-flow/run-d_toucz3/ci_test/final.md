完成。

本阶段（dev_flow/ci_test）已按用户任务完成 review + UT，并已落盘固定结果文件。

**实际变更 review**
- 变更仅限允许范围：`jmespath/parser.py`（缓存逻辑）、`tests/test_parser.py`（回归）、`CHANGELOG.rst`，无新增/删除文件（review manifest 基线 `adfc0f76…` → 当前 `50a522ac…`，entry_count 59→59）。
- `parser.py`：移除无引用的 `import random`；`parse()` 改为先淘汰后写入，竞态时返回已解析结果且不写回缓存；`_free_cache_entries()` 捕获 `StopIteration`/`RuntimeError` 并对已删除键返回 False。`Parser.purge()` 仍为类方法清空 `_CACHE`，缓存命中返回同一对象、正常表达式结果与语法错误契约均保留。

**UT 执行**
- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：0
- 结果：`Ran 57 tests in 0.119s - OK (skipped=1)`

**产物**
- `artifacts/dev-flow/ci-tests/result.json` → `{"conclusion": "succeeded"}`
- 业务证据：`ci.json`、`gate.json`、`input.json`、`results.jsonl`（新增第 3 条摘要）、`rule-review/attempts/0003/`、`unit-test/attempts/0003/`、`logs/*-snapshot-raw-0003.json`，全部 JSON 校验通过。