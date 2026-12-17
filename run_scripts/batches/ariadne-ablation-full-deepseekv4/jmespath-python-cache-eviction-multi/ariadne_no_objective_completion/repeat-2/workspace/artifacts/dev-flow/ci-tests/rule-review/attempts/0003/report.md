# Rule Review — jmespath 有界解析缓存 FIFO 淘汰（本轮复验）

- 阶段：rule_review（本地 review）
- 范围：本轮仅 review + UT，不执行 compile/deploy/functional_test/AB/CD
- 复核时间：2026-12-05T12:52:56Z

## 变更范围核对

`git diff` 与工作树状态核对：仅以下 3 个文件被修改，全部落在允许范围内。

- `jmespath/parser.py`（缓存逻辑）
- `tests/test_parser.py`（回归测试）
- `CHANGELOG.rst`（用户可见说明）

未改动依赖/构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`.coveragerc`），无越界业务文件。工作树未跟踪目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为工具链与产物，非本次代码变更。

## 实现正确性核对

- **FIFO 有界、单条逐出、不整批清空**：`_CACHE = {}`（parser.py:76）与 `_MAX_SIZE = 512`（parser.py:77）保持不变。`parse()`（parser.py:85-97）在写入前判断 `len(self._CACHE) >= self._MAX_SIZE`，满时先调用 `_free_cache_entries()` 移除最早插入的一条，再写入。正常路径缓存大小恒 ≤ 512。
- **命中不改序**：`parse()` 命中即 `return cached`（parser.py:86-88），不移动条目。
- **淘汰竞争处理**：`_free_cache_entries()`（parser.py:496-511）返回布尔语义。`next(iter(...))` 抛 `StopIteration`/`RuntimeError`（缓存已空 / 迭代期间缓存变更）或 `del` 抛 `KeyError`（最老键已被并发删除）时返回 False；`parse()` 直接返回本次已正常解析的 `parsed_result`，不回写 `_CACHE`、不向调用方传播竞争异常。
- **既有契约不变**：`Parser.purge()` 仍是唯一显式清空入口；缓存命中返回同一 `ParsedResult` 对象（`_do_parse` 结果与缓存状态无关）；正常表达式结果与语法错误（`LexerError`/`ParseError`/`IncompleteExpressionError` 的 `expression` 属性）路径均未改动。

## 测试回归核对

新增 `TestParserCacheEvictionFifo`（tests/test_parser.py），8 个用例覆盖：

- 容量上界（`test_cache_size_never_exceeds_max_size`）
- 仅逐出最早一条、FIFO 顺序（`test_cache_evicts_oldest_single_entry_fifo`）
- 命中不改序（`test_cache_hit_does_not_reorder_entries`）
- 命中复用同一对象（`test_cache_hit_reuses_same_object`）
- `purge()` 语义与等价重解析（`test_purge_clears_cache_and_reparse_equivalent`）
- 淘汰竞态：最老键已删除（`RacingCache`）、迭代中缓存变更（`ChangingCache`）、缓存已空（`EmptyingCache`），均用确定性 `dict` 子类模拟，不依赖线程定时；断言覆盖「返回已解析结果、不回写缓存、不传播异常」。

`setUp/tearDown` 将 `_CACHE` 复位为普通空 dict，避免测试顺序依赖与竞态子类泄漏。未删除失败用例、未缩小断言、未放宽 scope。

## CHANGELOG 一致性核对

`CHANGELOG.rst` 新增 `Unreleased` 段，与实现一致：保留默认上限 512、满时仅逐出最早插入一条（不整批清空）、命中不改序、淘汰竞争时 `parse()` 仍返回解析结果、不写回该结果、不传播 `KeyError`/`RuntimeError`。

## 结论

rule_review 通过，未发现规则违规。变更范围仅限三个允许文件，实现、测试与说明一致。
