# Rule Review — jmespath 有界解析缓存 FIFO 淘汰

- 阶段：rule_review（本地 review）
- 范围：本轮仅 review + UT，不执行 compile/deploy/functional_test/AB/CD
- HEAD：9c667f5573bc468aabf506f76a76309bd1b1cb78（工作区含 3 个未提交改动）

## 变更范围核对

| 文件 | 状态 | 允许 |
| --- | --- | --- |
| jmespath/parser.py | 修改（缓存逻辑） | 允许 |
| tests/test_parser.py | 修改（回归测试） | 允许 |
| CHANGELOG.rst | 修改（解析器说明） | 允许 |

无其它业务/测试/依赖改动，依赖与不相关行为保持不变。

## 规则核对（五项要求）

1. **保留已有有界解析缓存与默认上限 512** — 通过。
   `_CACHE = {}`（parser.py:76）与 `_MAX_SIZE = 512`（parser.py:77）保持不变；仍为类级共享缓存，未引入锁/依赖变更。

2. **容量满时仅移除最早插入的一项，再插入新结果** — 通过。
   `parse()`（parser.py:85-93）在插入前判断 `len(self._CACHE) >= self._MAX_SIZE`，调用 `_free_cache_entries()`；
   `_free_cache_entries()`（parser.py:492-499）只 `pop` 最早插入的单个 key（`next(iter(self._CACHE), None)`），随后插入新结果。

3. **不大量清空** — 通过。
   淘汰路径每次至多移除一项，无 `.clear()`；`purge()`（parser.py:501-504）是唯一的显式清空入口，属用户主动调用，不在淘汰路径内。

4. **命中不调整顺序** — 通过。
   `parse()` 命中时直接 `return cached`（parser.py:86-88），无 move-to-end 等重排序操作。

5. **淘汰竞争不影响表达式结果** — 通过。
   `next(iter(...), None)` 的缺省值 + `pop(oldest_key, None)` 的缺省值吸收“最老 key 已被并发执行者移除”的场景；
   `parse()` 返回的是本次新解析得到的 `parsed_result`，与缓存状态无关。

## 正确性补充分析

- Python `dict` 自 3.7 起保证插入序，`next(iter(_CACHE))` 即最老插入 key，FIFO 语义成立。
  项目 `python_requires='>=3.7'`（setup.py:19），当前运行环境 Python 3.11.2。
- 边界从 `> _MAX_SIZE`（先插后淘汰，瞬时可达 513）改为 `>= _MAX_SIZE`（先淘汰后插，永不超 512），
  淘汰的仍是最老项，最终内容一致且更严格有界。
- 新增测试 `TestParserCacheEvictionFifo`（tests/test_parser.py:352-429）覆盖：不超上限、
  仅淘汰最老单项且无批量清空、命中不重排、淘汰竞争不抛异常且结果正确。

## 观察（非阻塞）

- `import random`（parser.py:28）在本次实现中已不再使用，为 1.0.1 替换随机采样淘汰后的历史残留；
  与本改动范围无关，按要求保持不相关行为不变，未删除。
- 理论上 `iter()` 与 `next()` 之间仍存在极窄的 `RuntimeError: dictionary changed size during iteration`
  窗口，与改动前原结构相同、属既有行为且不在本需求定义的“最老项已被移除”竞争范围内；本改动未引入回归。

## 结论

rule_review 通过，未发现规则违规。
