# rule_review 报告（attempts/0002）

## 审查范围

对当前工作树相对基线 `0f939d14` 的实际变更做本地 review，仅涉及允许目录：

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

`git status` / `git diff --stat` 仅这三个文件被修改，未改动 `setup.py` / `pyproject.toml` / `requirements*.txt` / `tox.ini` 或其他模块，符合 REQ-5 / AC-5.1。依赖清单保持不变。

## 实际差异摘要

1. `jmespath/parser.py`
   - 移除未使用的 `import random`（全文已 grep 确认无 `random` 引用）。
   - `parse()` 未命中插入路径抽为 `_cache_expression()`：容量满（`len(_CACHE) >= _MAX_SIZE`）先调用 `_free_cache_entries()` 淘汰一项，失败则跳过写回；否则写入新结果。
   - `_free_cache_entries()` 改为返回布尔：`next(iter(_CACHE))` 取最早插入键，`try/except (StopIteration, RuntimeError)` 捕获空缓存与迭代期间变更，`pop(oldest_key, None)` 以默认值避免并发已淘汰同键时抛 `KeyError`。
2. `tests/test_parser.py`
   - `TestParserCaching` 新增 7 个回归测试：容量上界（512）、FIFO 单条目淘汰顺序、命中不改序、空缓存、目标键已删除、迭代期间变更、竞态下 parse 仍返回结果且不写回。
3. `CHANGELOG.rst`
   - 新增 `Unreleased` 节，记录 FIFO 单条目淘汰与淘汰竞态处理。

## 逐项审查结论（REQ-8 三类竞态 + 既有有界 FIFO）

| 审查项 | 结论 | 依据 |
| --- | --- | --- |
| 目标键已被删除 | 通过 | `pop(oldest_key, None)` 默认值返回 `None`（缓存从不存 `None`），判 `None` 返回 `False`，`_cache_expression` 跳过写回，`parse()` 返回已解析结果，无 `KeyError`。AC-8.1 / AC-8.4 / AC-8.5 |
| 迭代期间缓存变更 | 通过 | `next(iter(_CACHE))` 抛出的 `RuntimeError`（如 `dictionary changed size during iteration`）被 `except (StopIteration, RuntimeError)` 捕获返回 `False`，不写回、不抛错。AC-8.2 |
| 缓存已空 | 通过 | 空 dict 上 `next(iter(...))` 抛 `StopIteration`，被捕获返回 `False`，不写回、不抛错。AC-8.3 |
| 竞态下不写回且不传播 | 通过 | 三种竞态均使 `_free_cache_entries()` 返回 `False`，`_cache_expression` 直接 `return` 不写 `_CACHE`；`parse()` 始终返回 `parsed_result`。AC-8.4 / AC-8.5 |
| 默认上限 512 保持 | 通过 | `_MAX_SIZE = 512` 未改；`_CACHE` 仍为类级 dict；触发语义仍为容量满即淘汰。AC-1.1 |
| 容量满仅淘汰最早一项 | 通过 | 每次超限仅 `next(iter(_CACHE))` 取插入序首键删除一个，无 `clear()` / 随机 / 批量删除；整体清空仅由公开 `purge()` 触发。AC-2.1 / AC-2.2 / AC-2.3 |
| 命中不改序 | 通过 | `parse()` 命中直接 `return cached`，不删除 / 重插 / 移动，纯 FIFO 非 LRU。AC-3.1 |
| 缓存仅属优化 | 通过 | 淘汰竞争不改变解析结果；命中与重解析结果等价（既有 `test_compile_lots_of_expressions` / `test_thread_safety_of_cache` 通过）。AC-4.x |
| 变更范围与依赖 | 通过 | 仅三个允许文件改动，依赖清单与不相关行为不变；公开 API 不变。AC-5.1 / AC-5.2 |
| 回归测试正确性 | 通过 | 新测试用 `try/finally` 恢复 `_MAX_SIZE` 并 `purge()`；竞态用例用 `mock` 确定性模拟三种异常，断言返回 `False`、不写回、无异常逃逸。 |

## 非阻塞观察

`_cache_expression` 采用“先检查后写入”的容量判断：多线程在缓存处于 `_MAX_SIZE - 1` 时同时未命中并写入，理论上可令缓存瞬时/稳态处于 `_MAX_SIZE + 1`（后续每次写入仍只淘汰一项，故有界、不会无限增长，且缓存仅属优化、结果始终正确）。该点不在 REQ-8 三类竞态范围内，也不违反“无解除上界 / 无无限增长路径”的 AC 语义，故不阻塞本次 review。

## 结论

三类淘汰竞态（目标键已删除、迭代期间变更、缓存已空）均返回正常解析结果、不回写缓存、不把竞态传播给调用方；既有有界 FIFO 缓存、默认上限 512、容量满仅淘汰最早一项、命中不改序均未被破坏；变更严格限定三个允许文件，依赖与不相关行为不变。rule_review **passed**。

## 快照

- baseline_snapshot（HEAD `0f939d14` review 范围，59 文件）：`adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`
- review_snapshot（当前工作树 review 范围，59 文件，排除 `__pycache__` 生成物）：`437a58a0d72446b87fb81ff0da53238672a4c8334689d9a400c389c8558d1862`
- source_snapshot（`jmespath`，8 文件）：`674a92cc571f96350a0b5e5578c79fa4804949738437bca6234203eabf0af5a6`
- snapshot_generated_at：`2026-12-05T12:03:00Z`
