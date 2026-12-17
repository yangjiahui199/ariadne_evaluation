# rule_review 报告（attempt 0003）

## 结论

**PASS**：对 `jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst` 的实际
变更（相对基线 HEAD `c6551cd8`，工作区未提交变更）做本地 review，缓存 FIFO 逐出与
竞态容忍语义正确，未越出允许变更范围，且 Parser.purge()、缓存命中对象复用、正常
表达式结果、语法错误行为均未回归。

## 变更范围核对（git diff HEAD）

| 文件 | 变更内容 | 是否在允许范围 |
| --- | --- | --- |
| `jmespath/parser.py` | 移除无用 `import random`；`parse()` 改为满时先逐出再插入、竞态时跳过写回；`_free_cache_entries()` 增加竞态异常兜底并返回布尔 | 是（仅缓存逐出路径） |
| `tests/test_parser.py` | `TestParserCaching` 新增 `setUp(purge)`、缓存上限/FIFO/命中不重排 3 个用例，及淘汰竞态 3 个回归用例 + 辅助方法 | 是 |
| `CHANGELOG.rst` | 新增 `Unreleased` 节，记录 FIFO 有界缓存与竞态容忍语义 | 是 |

未触碰禁止文件；解析语法/业务逻辑（`_do_parse`/`_parse`）未改动。`import random`
确认已不再被 `jmespath/parser.py` 引用（全文件无 `random` 出现），移除安全。

## 缓存逐出语义逐项核对

当前实现（`jmespath/parser.py:86-110`、`jmespath/parser.py:509-522`）：

- 命中直接返回：`parse()` 先 `self._CACHE.get(expression)`，非空即返回，不移动条目，
  逐出顺序保持纯插入序（FIFO）。
- 满时先逐出再插入：`len(self._CACHE) >= _MAX_SIZE` 时先 `_free_cache_entries()` 逐出
  插入序最旧一条，再写入新条目；逐出失败则跳过写回。因此缓存永不超过 512。
- 单条逐出：`_free_cache_entries()` 仅 `next(iter(...))` + `del` 一条，不做整表清空。
- 竞态容忍：`StopIteration`（缓存已空）、`KeyError`（最旧键已被并发删除）、
  `RuntimeError`（迭代期间字典大小变化）均在 `_free_cache_entries()` 内部捕获并返回
  `False`；`parse()` 外层再兜底捕获同一组异常，确保竞态异常不外抛，调用方仍收到
  正常解析结果。

与基线对比：基线已具备 FIFO 单条逐出语义但未处理并发异常；本轮补齐竞态容忍并同步
CHANGELOG 与回归测试，属缓存逐出路径内的增强，未改变既有缓存语义（类级缓存、512
上限、命中不重排、`purge()` 清空均保持不变）。单线程正常路径下“先插入再逐出”与
“先逐出再插入”最终缓存集合与容量一致，无行为回归。

## 关键行为回归核对（本地实际执行）

直接运行本地验证脚本（仅本地解释器调用，非编译/部署/功能/AB/CD）：

- **Parser.purge()**：`purge()` 仍为 `cls._CACHE.clear()`，未改；验证 `purge()` 后
  缓存为空，再次解析得到内容等价的新对象。
- **缓存命中对象复用**：连续两次 `parse('a.b')` 返回同一对象（`is` 恒等），命中路径
  未改变。
- **正常表达式结果**：`jmespath.search('foo.bar', {'foo': {'bar': 'baz'}})` 返回
  `'baz'`，正常解析与查询语义未变。
- **语法错误行为**：`parse('foo[')` 抛 `ParseError` 且 `e.expression == 'foo['`；错误
  不入缓存（缓存长度仍为 0），语法错误路径未改变。

以上四项均通过，无回归。

## 回归测试覆盖核对（tests/test_parser.py）

- `test_cache_max_size`：缓存不超过 512。
- `test_cache_evicts_oldest_entries_in_fifo_order`：逐出最旧一条、保留次旧与最新条目、
  每次仅逐出一条（不整表清空）。
- `test_cache_hit_does_not_reorder_entries`：命中不改变插入序。
- `test_cache_purge`、`test_compile_lots_of_expressions`、`test_thread_safety_of_cache`
  保留。
- 三个竞态用例 `test_eviction_race_oldest_key_already_deleted`、
  `test_eviction_race_cache_resized_during_iteration`、
  `test_eviction_race_cache_already_empty` 通过 mock 注入三类异常，均断言返回
  `ParsedResult`、`expression` 匹配且不写回缓存。
- `setUp` 调用 `Parser.purge()` 保证类级共享缓存逐出顺序断言的确定性。

## 结论

缓存 FIFO 逐出与竞态容忍实现正确、回归测试覆盖到位、CHANGELOG 描述与实现一致；
purge、缓存命中复用、正常结果、语法错误四项行为均未回归。review 通过。
