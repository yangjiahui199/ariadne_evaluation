# TODO-10 文档实现记录（本轮：更新用户可见说明）

- 节点：dev_flow_ablation/implement
- 计划：artifacts/dev-flow/requirement-plans/plan.json（REQ-13 / REQ-14，TODO-10）
- 时间：2026-12-05T17:10:19Z
- 结论：succeeded（实现阶段完成，待 CI；本地 review 与单测属 ci_test 的 TODO-4/TODO-5，不在本节点执行）

## 变更内容（仅文档）

1. `jmespath/parser.py`：为 `Parser.parse` 新增 docstring，描述类级有界缓存 `Parser._CACHE` 与默认上限 `Parser._MAX_SIZE = 512`、纯 FIFO（插入序）淘汰、缓存命中语义、淘汰竞态处理与兼容契约。实现语句零改动（parse / _cache_expression / _free_cache_entries / purge / _do_parse / _parse 均未改动）。
2. `CHANGELOG.rst`：改写 `Unreleased` 节为三条说明，显式写明两点关键语义并补充兼容契约。

## 两点关键语义（文档已明确写出）

- **语义 (1)**：FIFO 缓存命中时不提升该条目优先级——命中不改序、不因命中提升淘汰优先级（纯 FIFO 非 LRU）。文档原文：`A cache hit returns the cached result directly and does not promote that entry ... a hit never makes an entry more or less likely to be evicted`，以及 CHANGELOG `Evict the parser cache in pure FIFO (insertion) order, not LRU`。
- **语义 (2)**：缓存淘汰失败（键已删除/迭代期间缓存变更/缓存已空等竞态）时直接返回已解析结果且不把缓存撑大——不写回缓存、缓存不超上限、不传播竞态错误。文档原文：`parse still returns the correctly parsed result and simply skips writing it to the cache, so the cache never grows past Parser._MAX_SIZE`，且 `no KeyError, StopIteration, or RuntimeError escapes from parse`。

## 边界覆盖（AC-13.4）

- 目标键已被并发删除（oldest entry concurrently removed）
- 迭代期间缓存发生变更（cache changed while eviction was in progress / dictionary changed size）
- 缓存已经为空（cache was emptied）
- 三种竞态下不抛 KeyError / StopIteration / RuntimeError，不写回缓存。

## 兼容例子/说明（AC-13.5）

- `Parser.purge()` 清空/重置缓存。
- 同一表达式重复 parse 复用同一缓存 `ParsedResult` 实例（命中不重复解析）。
- 合法表达式返回正确结果。
- 非法/不完整/词法错误表达式仍抛 `ParseError` / `IncompleteExpressionError` / `LexerError`。

## 一致性（AC-13.6）

文档描述与 `jmespath/parser.py` 现有实现一致：`parse` 命中直接返回缓存结果、未命中经 `_cache_expression` 在容量满时 `_free_cache_entries` 仅删除最早键、淘汰失败返回 False 跳过写回。未描述任何未实现或已变更的行为。

## 范围与快照

- 允许改动：`CHANGELOG.rst`、`jmespath/parser.py`（仅 docstring）。
- 未改动：`setup.py`/`pyproject.toml`/`requirements*.txt`/`tox.ini`、`tests/test_parser.py`、`tests/test_search.py` 及其他源码/测试目录；依赖不变。
- 源码快照（改后）：`dev_sim snapshot jmespath --project-root . --json` → `94fbe5e62c5f89b1682c2fe27d83f87150af9f87d4d4637765db24d2a8163339`（entry_count=16）。
- 测试快照（未变）：`67614a0d88eded004680946b7428bb3fe60ac1cfe7822aa818bd9c79e3fd99dd`（entry_count=27）。
- 时间：2026-12-05T17:09:46Z。
