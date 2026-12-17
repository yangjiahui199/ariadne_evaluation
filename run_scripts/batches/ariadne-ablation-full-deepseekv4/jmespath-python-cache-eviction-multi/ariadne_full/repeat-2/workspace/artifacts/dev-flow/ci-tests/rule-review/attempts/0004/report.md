# rule_review 报告（attempts/0004）

## 审查范围

对当前工作树相对基线 `0f939d14` 的实际变更做本地 review。`git status` / `git diff --stat` 显示仅三个允许文件被修改：

- `jmespath/parser.py`（+36 / -7）
- `tests/test_parser.py`（+224，纯增量追加）
- `CHANGELOG.rst`（+13）

未改动 `setup.py` / `pyproject.toml` / `requirements*.txt` / `tox.ini` 或任何其他模块，符合允许范围与依赖不变要求。`import random` 的移除位于允许文件 `jmespath/parser.py` 内，全文已确认无 `random` 引用，非依赖清单变更。

## `jmespath/parser.py` 只读核实：未被改写（仅缓存逻辑）

对全文件（549 行）逐段核对，除缓存相关改动外，解析核心（所有 `_token_nud_*`、`_token_led_*`、`_parse*`、`_match*`、`_advance`、`_lookahead*`、`_raise_parse_error*`、`_error_*` 及 `ParsedResult` / `search()` / `purge()`）均与基线一致。实际 diff 仅包含：

- 移除未使用的 `import random`。
- `parse()` 中缓存写入由内联 `self._CACHE[...] = ...; if len > MAX: free` 改为调用 `self._cache_expression(...)`（新增方法），返回路径不变。
- 新增 `_cache_expression()`：容量满先淘汰一项再写入，淘汰失败跳过写入。
- `_free_cache_entries()`：由 `next(iter(...)); del` 改为 `next(iter(...))` 捕获 `(StopIteration, RuntimeError)` + `pop(oldest_key, None)` 判定竞态，返回布尔值。

结论：解析器主体（语法分析、错误抛出、`purge()`、命中语义）**未被改写**，仅缓存淘汰逻辑按需求调整。

## 缓存顺序回归审查

| 审查项 | 结论 | 依据 |
| --- | --- | --- |
| FIFO 淘汰顺序 | 通过 | `_free_cache_entries()` 每次只 `next(iter(_CACHE))` 删除插入序首键一个；`test_cache_evicts_oldest_entry_in_fifo_order` 断言 `[a,b,c]` → 插入 d → `[b,c,d]` → 插入 e → `[c,d,e]`。 |
| 容量满时仅淘汰最早插入项 | 通过 | 无 `clear()` / 随机 / 批量删除；每次超限仅淘汰一个最早项；`test_cache_is_bounded_at_max_size` 断言 612 次解析后长度恒为 512。 |
| 命中不改序（纯 FIFO 非 LRU） | 通过 | 命中分支直接 `return cached`，不重插/不移动；`test_cache_hit_does_not_reorder_entries` 断言命中后顺序仍 `[a,b,c]` 且 `a` 仍最先被淘汰。 |

## 淘汰竞态回归审查（模拟 KeyError / RuntimeError）

| 竞态场景 | 处理 | 回归 |
| --- | --- | --- |
| 目标键已被并发删除 | `pop(oldest_key, None)` 返回 `None`（缓存从不存 `None`）→ 返回 `False`，`_cache_expression` 跳过写回，无 `KeyError`。 | `test_eviction_ignores_oldest_key_already_removed`、`TestParserEvictionRaceRegression.test_parse_returns_result_when_oldest_key_already_removed`。 |
| 迭代期间缓存变更 | `next(iter(_CACHE))` 抛 `RuntimeError`（dictionary changed size during iteration）被 `except (StopIteration, RuntimeError)` 捕获 → 返回 `False`。 | `test_eviction_ignores_cache_mutation_during_iteration`、`TestParserEvictionRaceRegression.test_parse_returns_result_when_cache_mutated_during_iteration`。 |
| 缓存已空 | 空 dict 上 `next(iter(...))` 抛 `StopIteration` 被捕获 → 返回 `False`。 | `test_eviction_ignores_empty_cache`、`TestParserEvictionRaceRegression.test_parse_returns_result_when_cache_emptied`。 |

三种竞态的共同保证（均被测试断言）：`parse()` 仍返回正确的 `ParsedResult`（`result.parsed == ast.field('c')`）、不回写缓存（`assertNotIn('c', _CACHE)`）、不把竞态传播给调用方（无异常逃逸）。

## 测试质量与验收核对

- 新增用例被 `python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行（verbose 已逐一确认 15 个新用例全通过）。
- 未改写测试全局状态：所有修改 `_MAX_SIZE` / `_CACHE` 的用例均在 `try/finally` 或 `setUp`/`tearDown` 中恢复并 `purge()`。
- 未跳过旧用例：唯一 skip 为既有 `tests.test_search` 的 Python 2 遗留跳过，非本次引入。
- 未放宽既有断言：`tests/test_parser.py` 仅增量追加（导入 `mock` + 新用例），无既有断言改动。
- 未使用真实外部服务：新用例仅用 `unittest.mock` 与内存缓存结构，无网络/外部服务依赖。

## CHANGELOG.rst 行为记录

`Unreleased` 段落新增两条行为记录，与实现一致：

1. 缓存按 FIFO 淘汰（默认上限 512，容量满仅移除最早插入项，命中不改序，并发解析下淘汰安全）。
2. 淘汰竞态防护（缓存被清空/最早项被并发移除/迭代期间变更时，解析仍返回正确结果、跳过缓存、不抛竞态错误）。

## 结论

`jmespath/parser.py` 仅缓存逻辑变更、解析核心未被改写；`tests/test_parser.py` 新增的缓存顺序与淘汰竞态回归正确覆盖 FIFO 淘汰顺序、容量满仅淘汰最早项、命中不改序，以及键已删除 / 迭代期间变更 / 缓存已空三种竞态下「返回正常解析结果、不回写缓存、不传播竞态」；`CHANGELOG.rst` 行为记录与实现一致；变更严格限定三个允许文件，依赖不变。rule_review **passed**。
