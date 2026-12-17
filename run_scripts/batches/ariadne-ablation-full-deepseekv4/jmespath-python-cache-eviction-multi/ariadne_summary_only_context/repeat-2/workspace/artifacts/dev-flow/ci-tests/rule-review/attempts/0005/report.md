# 本地 review 结论（rule-review attempt 0005，只读）

## 复核范围与方式
- 只读复核 git 工作区对 HEAD（基线 `0dedc31b`）的实际变更：`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`。
- 全程未修改任何源码/测试/文档；发现的缺陷与不一致仅记录在本结论，未擅自修改。
- 随后执行 `python3 -m unittest tests.test_parser tests.test_search` 并保存证据于 unit-test/attempts/0005/。

## 实际变更清单（git diff vs HEAD）
1. `CHANGELOG.rst`（+20）：新增 Unreleased 段，说明 FIFO 淘汰与并发竞态容忍。
2. `jmespath/parser.py`（+75/-4）：
   - 新增模块级哨兵 `_MISSING = object()`；
   - `Parser.parse()` 新增文档字符串（512 上限、FIFO 淘汰、命中不重排、淘汰失败三类场景与兼容例子）；
   - `Parser.parse()` 方法体：缓存写回前先按 `len(_CACHE) >= _MAX_SIZE` 淘汰最早项、`>`→`>=`、竞态时提前返回不写回；
   - `_free_cache_entries()` 重写为竞态容忍（捕获 StopIteration/RuntimeError，`pop(key, _MISSING)` 检测键已删除）。
3. `tests/test_parser.py`（+174）：`TestParserCaching` 新增 8 个用例。

## 改动本身正确性（逐项）
- FIFO 淘汰：非并发下 `len(_CACHE) >= _MAX_SIZE` 时先淘汰最早插入项再写入新结果，缓存稳定在 512，不再瞬时超过上限；最终状态与原“先写后删”实现一致。
- 命中不重排：`parse()` 命中路径直接 `get` 返回，不改变插入顺序（与原实现一致，新文档/测试明确该语义）。
- 竞态容忍：`_free_cache_entries()` 覆盖三类竞态——缓存已空（StopIteration）、迭代期间变更（RuntimeError）、键已删除（`pop` 返回 `_MISSING`），均返回 False；`parse()` 收到 False 时直接返回已解析结果、不写回缓存、不向调用方传播异常。逻辑正确。
- 哨兵使用正确：缓存值恒为 `ParsedResult`，不会与 `_MISSING` 冲突，`pop(key, _MISSING) is _MISSING` 判断可靠。

## 边界条件
- 三类竞态均被确定性复现测试覆盖并通过（注入 dict 子类覆盖 `__iter__` + 临时 `_MAX_SIZE=1`，finally 恢复，不依赖线程定时）。
- 观察点 A（非阻断）：`len(_CACHE)` 检查与写入之间非原子。多线程并发解析不同表达式且缓存恰在容量边界时，多个线程可能都通过 `>= _MAX_SIZE`（或都低于上限）判断，导致缓存最终略超 `_MAX_SIZE`（原“先写后删”实现可在并发下自我收敛到上限以内，新“先删后写”实现存在向上漂移窗口）。文档中“never grows beyond _MAX_SIZE”在并发下并非严格保证；不影响解析正确性，既有 `test_thread_safety_of_cache` 仅断言无异常、不断言严格上界。仅记录，未修改。
- 观察点 B（既有注释，非本次引入）：`jmespath/parser.py` 类级注释“The _MAX_SIZE most recent expressions are cached”仍用“most recent”，与 FIFO（淘汰最早插入项）语义不完全一致；本次新文档字符串明确 FIFO 后该注释更显不准确。仅记录，未修改。

## 回归测试与文档一致性
- 8 个新增用例覆盖：上限 512、FIFO 淘汰最早项、命中不重排、单键淘汰无批量清空、三类竞态（键已删除/迭代变更/缓存已空）。与代码、CHANGELOG、文档字符串一致，且 `python3 -m unittest tests.test_parser tests.test_search` 全部通过（55 通过、1 基线跳过）。
- `tests/test_search.py` 无缓存相关用例，本次变更未触及；其跳过用例 `test_can_handle_long_ints` 为基线既有 skip。
- 逐字要求：「FIFO 命中不提升优先级」「淘汰失败时直接返回已解析结果而不把缓存撑大」在 `CHANGELOG.rst` 与 `Parser.parse` 文档字符串中均逐字出现，且解释一致。

## 范围核对（重要，仅记录不修改）
- 当前需求计划 `requirement-plans/plan.md` 将本轮收缩为“仅说明改动”：允许仅改 `CHANGELOG.rst` 与 `jmespath/parser.py` 的文档字符串/注释；禁止修改缓存/解析逻辑、禁止修改测试、禁止新增功能（REQ-20 / AC-20 / Constraints）。
- 但工作区实际 `git diff`（对 HEAD）同时包含：parser.py 的缓存逻辑修改（`parse`/`_free_cache_entries`/`_MISSING`）与 tests/test_parser.py 的 8 个新用例。AC-20 字面“实际 diff 仅涉及文档字符串/注释、不修改测试、无功能变更”在“实际 diff”口径下未满足。
- 同时 plan.md 第 83 行与 `implementations/implementation.json` 声称这些功能实现与测试为“既有、已存在于工作区”并停用，`implementation.json` 的 REQ-20 证据声称“本轮仅修改 CHANGELOG.rst 与文档字符串、未改动缓存/解析逻辑、未修改测试”。由于工作区未提交，git 无法区分“本轮增量”与“既有存量”，但该证据与工作区实际 diff 内容不一致。
- `ci-tests/input.json` 的任务口径（复核缓存淘汰竞态逻辑 + 新增/修改回归测试 + CHANGELOG/说明）与 plan.md 的口径（仅说明、测试仅用于验证且不新增/修改用例）互相不一致。
- 结论：代码逻辑正确、测试通过、代码/测试/文档三者内部一致；但“仅说明改动”的计划范围与实际 diff（含功能逻辑修改与新增测试）存在不一致，需人工确认该功能实现是否应视为“既有存量保留”。本条仅记录，未做任何修改。

## 单元测试证据
- 命令文本、退出码与完整输出见 `artifacts/dev-flow/ci-tests/unit-test/attempts/0005/`（command.txt / exit_code.txt / report.txt / meta.json）。
- 结论：`Ran 55 tests ... OK (skipped=1)`，退出码 0。
