# rule_review 报告（attempts/0005）

## 审查范围与结论摘要

本轮（seq 7 / TODO-10 / REQ-13 / REQ-14）范围收紧为**仅更新用户可见说明**。对实际变更做本地 review，结论：rule_review **passed**，变更严格限定为说明文档。

## 本轮实际变更（docs-only）

依据 `artifacts/dev-flow/implementations/changes.jsonl` 本轮（`changed_at=2026-12-05T17:10:19Z`，`action=updated`，`todos=["TODO-10"]`）记录，本轮 `files=["CHANGELOG.rst", "jmespath/parser.py"]`，与 `implementation.json` 的 `files` 段一致：

- `jmespath/parser.py`：仅为 `Parser.parse` **新增 docstring**，实现语句（`parse` / `_cache_expression` / `_free_cache_entries` / `purge` / `_do_parse` / `_parse` 等）零改动。
- `CHANGELOG.rst`：改写 `Unreleased` 节为三条说明，显式写明两点关键语义并补充兼容契约。
- 未改 `tests/test_parser.py`、`tests/test_search.py`；未改依赖清单（`setup.py` / `pyproject.toml` / `requirements*.txt` / `tox.ini` 等均无 diff）。

## 语义 (1)：FIFO 命中不提升优先级（已明确写出）

- `CHANGELOG.rst:4-9`：「Evict the parser cache in pure FIFO (insertion) order, not LRU … A cache hit returns the cached result directly and does not promote that entry, so a hit never changes its position in eviction order and never makes it more or less likely to be evicted.」
- `jmespath/parser.py:92-96`（docstring）：「A cache hit returns the cached ``ParsedResult`` directly and does not promote that entry: the hit leaves its position in eviction order unchanged … Only a fresh parse (re)inserts an entry at the end of the eviction order.」

命中不改序、不因命中提升淘汰优先级、纯 FIFO 非 LRU —— 三点均被文档显式覆盖。

## 语义 (2)：淘汰失败直接返回结果、不写回、不撑大、不传播竞态（已明确写出）

- `CHANGELOG.rst:10-15`：「… parsing still returns the correct result and simply skips caching it instead of raising a race-related error. In these cases the cache never grows past its bound, and no ``KeyError``, ``StopIteration`` or ``RuntimeError`` escapes from ``parse()``.」
- `jmespath/parser.py:98-105`（docstring）：「``parse`` still returns the correctly parsed result and simply skips writing it to the cache, so the cache never grows past ``Parser._MAX_SIZE`` … no ``KeyError``, ``StopIteration``, or ``RuntimeError`` escapes from ``parse``.」

覆盖三类边界：缓存已空（emptied）、最老项已被并发删除（oldest entry concurrently removed）、迭代期间缓存变更（cache changed while eviction was in progress）。

## 边界与兼容例子（已补充）

- `CHANGELOG.rst:16-21` 与 `jmespath/parser.py:107-115`（docstring）均列出：`Parser.purge()` 清空/重置、重复 parse 复用同一缓存 `ParsedResult` 实例（命中不重复解析）、合法表达式结果正确、非法/不完整/词法错误表达式仍抛 `ParseError` / `IncompleteExpressionError` / `LexerError`。

## 文档与实现一致性（只读核实）

- `parse()`（`jmespath/parser.py:117-122`）：命中直接 `return cached`，不重插不移动 → 与「命中不改序」一致。
- `_cache_expression()`（`jmespath/parser.py:124-134`）：`len(_CACHE) >= _MAX_SIZE` 时先 `_free_cache_entries()`，返回 `False` 即 `return`（不写回）→ 与「淘汰失败不写回、不撑大」一致。
- `_free_cache_entries()`（`jmespath/parser.py:533-549`）：`next(iter(_CACHE))` 捕获 `(StopIteration, RuntimeError)`；`pop(oldest_key, None) is None` 判定键已被并发删除；均返回 `False` → 与「键已删除/迭代期间变更/缓存已空三类竞态不抛异常」一致。

文档描述与现有实现一致，未描述任何未实现或已变更的行为。

## 范围/快照核实

- `git diff --name-only`：仅 `CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py` 三个文件；其中 `tests/test_parser.py` 为早前轮次（TODO-2/TODO-7/TODO-9）改动，本轮未改，`tests/test_search.py` 全程无 diff。
- `dev_sim snapshot`（只读）实测当前源码快照 `94fbe5e62c5f89b1682c2fe27d83f87150af9f87d4d4637765db24d2a8163339`（entry_count=16）、测试快照 `67614a0d88eded004680946b7428bb3fe60ac1cfe7822aa818bd9c79e3fd99dd`（entry_count=27），与 `implementation.json` / `source.json` 记录一致；测试快照与 docs 轮次前一致，佐证本轮未改测试。

## 结论

两点关键语义已在 `CHANGELOG.rst` 与 `Parser.parse` docstring 中显式、准确写出；边界（三类竞态）与兼容例子（purge/命中复用/合法结果/非法报错）齐全；文档与实现一致；本轮变更严格限定为说明文档（`CHANGELOG.rst` + `jmespath/parser.py` 仅新增 docstring），未新增功能、未改解析实现逻辑、未改依赖、未改 `tests/test_parser.py` 与 `tests/test_search.py`。rule_review **passed**。
