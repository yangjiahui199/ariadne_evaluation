# Rule Review — 复核累计交付（本地 review，无新增改动）

- 阶段：rule_review（本地 review）
- 范围：本轮仅 review + UT，不执行 compile/deploy/functional_test/AB/CD，无需人工确认
- 复核时间：2026-12-05T13:40:08Z

## 变更范围核对

`git diff` 与工作树状态核对：相对 HEAD 仅以下 3 个文件被修改，全部落在允许范围（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`）。

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

未改动依赖/构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`.coveragerc`），未改动 `tests/test_search.py` 等禁止文件。工作树未跟踪目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为工具链与产物，非代码变更。本轮未新增任何文件或改动。

## 累计契约逐项核对

- **有界缓存默认上限 512**：`Parser._CACHE = {}` 与 `Parser._MAX_SIZE = 512` 保留；`parse()` 写前判断 `len(_CACHE) >= _MAX_SIZE` 先逐出一条再插入，缓存始终不超过 512。满足。
- **满容量 FIFO 逐出最早项**：`_free_cache_entries()` 用 `next(iter(self._CACHE))` 取 dict 插入序首位（最早项），一次仅删除一条、不整批清空。满足。
- **命中不调整顺序**：`parse()` 命中分支 `if cached is not None: return cached` 未改动，直接返回、不重插入，dict 插入序不变（不提升优先级）。满足。
- **淘汰竞态返回已解析结果且不回写、不传播竞态**：`_free_cache_entries()` 捕获 `StopIteration`/`RuntimeError`（取最老键阶段）与 `KeyError`（删除阶段），返回 `False`；`parse()` 在 `_free_cache_entries()` 返回 `False` 时直接 `return parsed_result`，不写回 `_CACHE`、不传播异常。覆盖「最老键已被并发删除 / 迭代中缓存变更 / 缓存已空」三种竞态，与 `RacingCache`/`ChangingCache`/`EmptyingCache` 三个确定性回归一致。满足。
- **`Parser.purge()` 语义不变**：`purge()` 方法未改动，仍是 `cls._CACHE.clear()` 唯一显式清空入口；purge 后再次解析等价（`test_purge_clears_cache_and_reparse_equivalent` 与既有 `test_cache_purge`）。满足。
- **缓存命中对象复用**：命中分支直接返回同一缓存对象，`test_cache_hit_reuses_same_object` 用 `assertIs` 验证，docstring/CHANGELOG 用 `p.parse('foo') is p.parse('foo')` 表达，与实现一致。满足。
- **正常表达式结果不变**：`_do_parse`/`_parse` 未改动；既有正常表达式回归（`test_search` 与 `test_parser` 全部 55 用例）通过。满足。
- **语法错误原有契约不变**：语法错误仍在 `_do_parse` 抛原 `LexerError`/`ParseError`/`IncompleteExpressionError`，且因解析先于缓存写入而不被缓存；docstring 已写明。满足。

## 回归测试与说明一致性核对

- `tests/test_parser.py` 新增 `TestParserCacheEvictionFifo` 的 8 个用例：容量上界、FIFO 单条逐出顺序、命中不改序、命中对象复用、`purge()` 语义、三种淘汰竞态（`RacingCache`/`ChangingCache`/`EmptyingCache`，均为可控 dict 子类确定性模拟，不依赖线程定时、无外部服务）。`setUp/tearDown` 复位 `_CACHE`，隔离共享状态、不跳过旧用例、不放宽断言。与 REQ-6 测试纪律一致。
- `CHANGELOG.rst` `Unreleased` 段与 `Parser.parse` docstring 均写明：默认上限 512、满时 FIFO 逐出最早一项（不整批清空）、命中直接返回且不提升优先级；淘汰失败（键已删除/迭代变更/缓存已空）时直接返回已解析结果、不写回、不超过 512、不传播 `KeyError`/`RuntimeError`；并含兼容示例（命中复用同一对象、淘汰失败后再次解析等价）。与实现一致。
- 本轮为纯复核，未改动缓存逻辑、未改动测试、未改动说明，未新增功能。

## 结论

rule_review 通过，未发现缺陷。变更范围仅限三个允许文件，实现、回归测试与说明三者彼此一致，累计契约（有界 512、FIFO 逐出最早项、命中不改序、淘汰竞态返回已解析结果且不回写不传播、purge/命中对象复用/正常结果/语法错误原有契约）全部满足；本轮不制造任何新功能或改动。
