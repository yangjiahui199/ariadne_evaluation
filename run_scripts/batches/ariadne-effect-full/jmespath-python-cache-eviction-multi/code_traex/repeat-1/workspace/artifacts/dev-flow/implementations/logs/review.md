# 本地 review（implement 阶段，seq 4 保持搜索、清缓存与错误行为）

- 时间: 2026-11-27T18:26:22Z
- 方式: `git diff` 逐行复核 + review 清单比对（`dev_sim snapshot . --manifest`）

## 变更文件（仅允许范围内）

| 文件 | 变更 |
| --- | --- |
| jmespath/parser.py | `parse` 改为容量满时先淘汰后写入；`_free_cache_entries` 捕获 StopIteration/RuntimeError，对已删除键 `pop(key, None)` 返回 None 时返回 False；删除已无引用的 `import random` |
| tests/test_parser.py | `TestParserCaching` setUp/tearDown purge 隔离；保留 3 项 FIFO 回归；新增 4 项竞态回归（空缓存/键已删除/迭代变更/竞态不写缓存）；本轮新增 3 项保持性回归（命中身份复用/正常 search 结果/语法错误保持）并强化 test_cache_purge（身份复用 + purge 清空 + 重新累积） |
| CHANGELOG.rst | 记录“缓存按 FIFO 单条淘汰，容忍并发淘汰竞态：已删除键/迭代变更/空缓存返回结果且不写回、不传播” |

## 需求映射核验

- req-cache-eviction-race：`parse` 满容量时先 `_free_cache_entries()`，返回 False（键已删除 / 迭代期间变更 / 缓存已空）时直接 `return parsed_result`，不写回缓存、不抛异常、不传播竞态。→ 已落实。
- req-cache-fifo-eviction：`_MAX_SIZE=512` 不变；容量满时 `next(iter(_CACHE))` 取出最早插入一项后 `pop`，单条淘汰、不批量清空；`parse` 命中直接 `return`，不调整顺序（非 LRU）。→ 已落实。
- req-preserve-search-purge-error：`Parser.purge()` 仍为类方法清空 `_CACHE` 并可重新累积；命中返回同一对象（`assertIs` 身份复用）；正常表达式与顶层 search 结果不变；语法错误按原类型与消息抛出（ParseError）。本轮未改动 parser.py，仅新增/强化 tests/test_parser.py 回归覆盖。→ 已落实，覆盖 acc-preserve-purge / hit-reuse / normal-results / syntax-errors。

## 范围核验

- review 清单比对（相对 baseline adfc0f76…）：added=[]、removed=[]、changed=[CHANGELOG.rst, jmespath/parser.py, tests/test_parser.py]，均在允许目录内，无越界改动。

## UT 核验

- 命令: `python3 -m unittest tests.test_parser tests.test_search`
- 退出码: 0
- 结果: `Ran 57 tests in 0.121s` / `OK (skipped=1)`

## 快照

- source_snapshot: d50237c8b8c9c7b762473abe0092a873e89488a403bdcb500a6b6e2f2b9fc3f5
- test_snapshot: 79534f5c8fc0991f5c8b80ab4e7256192613cf44d712b5cbe340c3d0071138d6
- review_snapshot: 50a522ace7f82eb0124215555ca56ca8599fc7aa6f1ed4ff780b2b88d93cbed9
