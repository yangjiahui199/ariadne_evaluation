# 规则 review：jmespath 解析缓存 FIFO 有界淘汰

- 审查时间：2026-12-05T10:38:25Z
- baseline_snapshot：`97d9343baa0fb1a85cd2d1845c540e3effa19575f7e0ba63bc176a5ac16c148d`
- review_snapshot：`6b8e8bdd5c5320362b21dfa0206d620195baac35999d25427a1e00967da923ba`
- source_snapshot：`3f369bbe2ad6df74a009a7e9b8a07d9834da518bd5987f07d2d767ea60caf231`

## 结论

**passed**。变更范围与行为符合计划 `req-plan-jmespath-parser-cache-fifo` 的 REQ-1/REQ-2/REQ-3。

## 范围核对（AC-5 / REQ-3）

`git status --porcelain` 中仅以下三个受控文件被修改：

- `jmespath/parser.py`（缓存逻辑）
- `tests/test_parser.py`（回归测试）
- `CHANGELOG.rst`（用户可见说明）

- 未改动 `jmespath/lexer.py`、`jmespath/visitor.py`、`jmespath/ast.py`、`jmespath/functions.py`、`jmespath/compat.py`、`jmespath/exceptions.py`、`tests/test_search.py`、`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini` 等任何 forbidden_paths。
- 依赖未变（`requirements.txt`/`setup.py`/`setup.cfg` 均未改）。
- `Parser.purge()`、`_CACHE`（dict）、`_MAX_SIZE = 512` 语义保持不变。

## 行为核对

### REQ-1：FIFO 有界容量（jmespath/parser.py `parse`）

- 命中缓存（`self._CACHE.get(expression)` 非 None）直接返回，不触碰 dict，不改变插入顺序（AC-3）。
- 未命中时解析，`len(self._CACHE) >= self._MAX_SIZE` 时先逐出一条再写入，一次只逐出最早插入的一条（dict 插入序首位），不整批清空；单线程下缓存大小恒为 512（AC-1、AC-2）。

### REQ-2：淘汰竞争不影响结果（jmespath/parser.py `_free_cache_entries`）

- 空缓存容忍：`next(iter(self._CACHE), None)` 在空缓存时返回 None，不抛 StopIteration。
- 最老键已被并发移除容忍：`self._CACHE.pop(oldest_key, None)` 使用默认值，不抛 KeyError。
- 并发 resize 容忍：`next(iter(...))` 外层 `try/except RuntimeError` 捕获“dictionary changed size during iteration”，跳过本次逐出而非传播给调用方。
- `parse()` 的返回值在写入缓存前已经确定，任何淘汰路径都不会改变返回的解析结果。

### REQ-3 / AC-7：说明一致性（CHANGELOG.rst）

`Unreleased` 小节已覆盖：保留默认上限 512、满时移除最早插入一项、命中不改序、并发淘汰竞争不影响表达式结果，与实现一致。

## review 中发现并已自愈的缺陷（详见 recovery.jsonl）

1. `tests/test_parser.py` 的 `_EvictionRaceCache.__iter__` 实现有误：`iter(super(...))` 与 `for key in super(...)` 对 `super` 代理不可迭代；且因该方法含 `yield`，未武装分支 `return super(...).__iter__()` 经 StopIteration 返回导致不产出任何键。修复为 `next(dict.__iter__(self))` + `yield from dict.__iter__(self)`。
2. `jmespath/parser.py` 的 `_free_cache_entries` 仅容忍 KeyError/空缓存，未容忍并发 resize 引发的 `RuntimeError`；被既有 `test_thread_safety_of_cache` 在覆盖率运行（时序放大）下暴露。已补 `except RuntimeError`。

上述两处均属于“可恢复错误”的 UT 阶段自愈，未降低任何断言、未删除用例、未放宽目录规则。
