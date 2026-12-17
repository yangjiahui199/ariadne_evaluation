# rule_review 报告（attempt 0002）

- 节点：`dev_flow_ablation/ci_test`
- 审查对象：本轮 `jmespath/parser.py` 缓存淘汰竞争处理的实际变更（工作树相对基线 `git diff`）
- 结论：**passed**（无违规、无需修改）

## 变更范围核对

实际改动文件仅 3 个，全部落在允许集合内：

- `CHANGELOG.rst`
- `jmespath/parser.py`
- `tests/test_parser.py`

禁止文件（`requirements.txt`、`setup.py`、`tox.ini`、其他 `jmespath/*.py`、其他 `tests/*`）均无 diff。未跟踪目录 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 属 review scope 排除项。

`jmespath/parser.py` 中删除的 `import random` 是无用导入（全文件无任何 `random.` 引用，已用 grep 核验）；`tests/test_parser.py` 自含 `import random/string/threading`，删除不影响行为。

## 重点核验（本轮专项）

### 1. `_free_cache_entries` 的竞态防护（`jmespath/parser.py:489-509`）

```python
def _free_cache_entries(self):
    try:
        oldest = next(iter(self._CACHE))
    except (StopIteration, RuntimeError):
        return
    self._CACHE.pop(oldest, None)
```

逐条核验：

| 核验点 | 结果 | 依据 |
| --- | --- | --- |
| `try/except (StopIteration, RuntimeError)` 包裹 `next(iter(self._CACHE))` | 通过 | `parser.py:505-508`，缓存已空时 `next(iter({}))` 抛 `StopIteration`，迭代期变更（dict size 变化）抛 `RuntimeError`，两者均被吞掉并 `return`，不向调用方传播竞态 |
| `self._CACHE.pop(oldest, None)` 处理最老键已被删除 | 通过 | `parser.py:509`，带默认值 `None`，若 `oldest` 已被另一执行者移除则返回 `None` 而不抛 `KeyError` |

### 2. 三种竞争场景的收敛行为

`parse()`（`parser.py:82-90`）先 `_do_parse` 得到全新解析结果、再写缓存、超限时调用 `_free_cache_entries`，最后无条件 `return parsed_result`：

| 场景 | 结果 | 写回缓存 | 传播竞态 |
| --- | --- | --- | --- |
| 键已删除（`oldest` 在 `pop` 前被移除） | 返回正常解析结果 | 否（eviction 路径仅 `pop`，不写新结果） | 否（`pop(..., None)` 不抛） |
| 迭代期变更（dict size 变化触发 `RuntimeError`） | 返回正常解析结果 | 否（`return` 前无写入） | 否（`RuntimeError` 被吞） |
| 缓存已空（`StopIteration`） | 返回正常解析结果 | 否（`return` 前无写入） | 否（`StopIteration` 被吞） |

三场景下 `parse()` 的 `parsed_result` 来自 `_do_parse` 全新解析，与缓存状态无关，故缓存淘汰竞争不影响表达式结果。

### 3. 保持不变项的核对

| 项 | 结果 | 依据 |
| --- | --- | --- |
| 命中路径不改序 | 通过 | `parser.py:83-85` `cached = self._CACHE.get(...); if cached is not None: return cached` 直接返回、不重插；命中不触碰 `_free_cache_entries` |
| `purge()` 不变 | 通过 | `parser.py:511-514` 仍为 `cls._CACHE.clear()` |
| `_MAX_SIZE = 512` 不变 | 通过 | `parser.py:74` 仍为 `_MAX_SIZE = 512` |
| 单条 FIFO 淘汰 | 通过 | `next(iter(self._CACHE))` 取最早插入键，`pop` 一次仅删一条，不批量清空（dict 在 Python>=3.7 保序） |
| 命中不改序 | 通过 | 同上，命中路径不重插 |

## 测试侧核对（`tests/test_parser.py`）

- `test_max_size_is_512` 断言上限 512。
- `test_fifo_evicts_single_oldest_entry` 验证溢出仅淘汰最早一条、缓存大小恰为 512。
- `test_cache_hit_does_not_reorder` 验证命中不改变 FIFO 淘汰顺序。
- `test_eviction_on_empty_cache_does_not_raise` / `test_eviction_when_oldest_key_already_removed` / `test_eviction_when_cache_mutated_during_iteration` 覆盖三种竞态场景不抛异常。
- `test_thread_safety_of_cache` 加强为 10 线程并发解析，并逐项断言返回结果 `parsed.parsed == fresh_parser._do_parse(expression).parsed`（淘汰竞争不改变结果）。

## 结论

全部核验点通过，实际变更与任务要求一致，无范围外改动、无依赖变更、无行为回归。rule_review **passed**。
