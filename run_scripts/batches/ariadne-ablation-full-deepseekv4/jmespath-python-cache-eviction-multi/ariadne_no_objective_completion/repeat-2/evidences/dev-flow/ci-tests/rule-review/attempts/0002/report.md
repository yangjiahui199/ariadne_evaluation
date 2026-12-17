# Rule Review — jmespath 有界解析缓存 FIFO 淘汰（复验）

- 阶段：rule_review（本地 review）
- 范围：本轮仅 review + UT，不执行 compile/deploy/functional_test/AB/CD
- baseline_snapshot：`97d9343baa0fb1a85cd2d1845c540e3effa19575f7e0ba63bc176a5ac16c148d`
- review_snapshot：`03befefe33fc67ca108426e952be366e7bc2842bf6f472fc644f59cae077f447`
- source_snapshot：`2990b66a1ab21aa56e5c6025a3f01143bd41cc97bcd54a10899f05a948666dc6`
- review_snapshot_generated_at：`2026-12-05T11:49:14Z`

## 变更范围核对（AC-5）

`dev_sim snapshot . --exclude artifacts --exclude .dev_sim_data --manifest` 与 worktree 基线逐文件比对：

- 修改文件（3 个，全部在允许范围内）：
  - `jmespath/parser.py`（缓存逻辑）
  - `tests/test_parser.py`（回归测试）
  - `CHANGELOG.rst`（用户可见说明）
- 新增/删除业务文件：0 个。
- 依赖与构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`.coveragerc`）未改动，`dependencies_unchanged=true` 成立。
- `git diff --stat` 同样仅显示上述 3 个文件（+170/-6）。

结论：变更范围严格限制在 `jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst` 三个允许路径内，无越界改动。

## 实现正确性核对

### REQ-1 / AC-1 / AC-2：FIFO 有界、单条逐出、不整批清空

- `_CACHE = {}`（parser.py:76）与 `_MAX_SIZE = 512`（parser.py:77）保持不变。
- `parse()`（parser.py:85-97）在写入前判断 `len(self._CACHE) >= self._MAX_SIZE`，满时先调用 `_free_cache_entries()` 移除最早插入的一条（dict 插入序首位，Python 3.7+ 保证），再写入新结果。正常路径缓存大小恒 ≤ 512，无瞬时 513 状态。
- `_free_cache_entries()`（parser.py:496-511）每次最多 `del` 一个 key，无 `.clear()`、无批量清空；`purge()`（parser.py:513-516）仍是唯一的显式清空入口，语义不变。

### REQ-1 / AC-3：命中不改序

- `parse()` 命中时 `return cached`（parser.py:86-88），不移动条目、不改插入顺序。

### REQ-4 / AC-8 / AC-9 / AC-10：淘汰期间竞争处理

`_free_cache_entries()` 的返回语义为布尔：成功逐出一条返回 True；检测到竞争返回 False，此时 `parse()` 直接返回本次已正常解析的 `parsed_result`，不回写 `_CACHE`（parser.py:90-95）。

- **AC-8 最老键已被删除**：`next(iter(...))` 得到 key 后 `del self._CACHE[oldest_key]` 抛 `KeyError` → 捕获返回 False → 不写回、不传播。
- **AC-9 迭代期间缓存变更**：`next(iter(...))` 抛 `RuntimeError: dictionary changed size during iteration` → 捕获返回 False → 不写回、不传播。
- **AC-10 缓存已空**：`next(iter(...))` 抛 `StopIteration` → 捕获返回 False → 不写回、不传播。

竞争只影响「是否缓存」，不影响 `parse()` 返回的解析结果（结果来自 `_do_parse()`，与缓存状态无关），符合「缓存仅为优化」。

### REQ-3：无关行为不变

- `purge()` 语义、`_do_parse()` 的错误处理（`LexerError`/`ParseError`/`IncompleteExpressionError` 的 `expression` 属性）均未改动。
- `import random`（parser.py:28）为 1.0.1 随机采样淘汰后的历史残留，属既有未使用导入，与本改动无关，按要求保持不变。

## 测试回归核对（TODO-2）

- 新增 `TestParserCacheEvictionFifo`（tests/test_parser.py:352-481），6 个用例逐条覆盖：
  - AC-1 `test_cache_size_never_exceeds_max_size`（容量上界）
  - AC-2 `test_cache_evicts_oldest_single_entry_fifo`（仅逐出最早一条、顺序断言）
  - AC-3 `test_cache_hit_does_not_reorder_entries`（命中不改序）
  - AC-8 `test_eviction_race_oldest_key_deleted_does_not_cache_result`（RacingCache 可控模拟）
  - AC-9 `test_eviction_race_iteration_change_does_not_propagate_or_cache`（ChangingCache 可控模拟）
  - AC-10 `test_eviction_race_empty_cache_does_not_cache_result`（EmptyingCache 可控模拟）
- 既有 `TestParserCaching`（thread-safety、purge、大量编译）覆盖 AC-4/AC-6 的并发与基础路径。
- 竞态均用确定性 `dict` 子类模拟，不依赖脆弱的线程定时；`setUp/tearDown` 复位 `_CACHE`，测试顺序无关。
- 未删除失败用例、未缩小断言、未放宽统计 scope。

## CHANGELOG 一致性核对（AC-7）

`CHANGELOG.rst` 新增 `Unreleased` 段（CHANGELOG.rst:1-14），与实现一致地说明了：保留默认上限 512、满时仅逐出最早插入一条（不整批清空）、命中不改序、淘汰竞争（键已删除 / 迭代变更 / 缓存已空）时 `parse()` 仍返回解析结果、不写回该结果、不传播 `KeyError`/`RuntimeError`。措辞与实现逐项一致，无夸大、无遗漏。

## 结论

rule_review 通过，未发现规则违规。范围仅限三个允许文件，实现、测试与说明一致。
