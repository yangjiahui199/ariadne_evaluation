# rule_review 报告（attempt 0001）

- 阶段：rule_review（本地差异与规则检查）
- 对照基线：`artifacts/dev-flow/worktree/baseline.json`（baseline_snapshot `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`）
- 当前 review_snapshot：`60908a2f734bcfc536ddf186a62191b4af94ca10535850e68eb4cc3d8b80f115`
- 结论：passed

## 1. 变更文件范围（R6 / AC-6）

`git diff --name-only` 仅列出 3 个文件，全部落在允许集合内：

- `jmespath/parser.py`（仅缓存逻辑）
- `tests/test_parser.py`（仅回归）
- `CHANGELOG.rst`（说明）

未改动任何禁止文件：`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`，以及 `jmespath` 下的 `lexer.py`、`ast.py`、`visitor.py`、`exceptions.py`、`functions.py`、`compat.py`、`__init__.py` 均无 diff。

## 2. 需求逐项核验

| 需求 | 结论 | 证据 |
| --- | --- | --- |
| R1 保留有界缓存与默认上限 512 | 满足 | `_CACHE = {}` 与 `_MAX_SIZE = 512` 保持不变（parser.py:75-76） |
| R2 容量满先移除最早插入项再写入 | 满足 | `parse()` 在 `len(_CACHE) >= _MAX_SIZE` 时先 `_free_cache_entries()` 再 `_CACHE[expression] = parsed_result` |
| R3 不大量/整批清空 | 满足 | `_free_cache_entries()` 单条移除最早插入项（`next(iter(_CACHE))` + `del`），无 `clear()`、无批量/随机抽样删除 |
| R4 命中不调整插入顺序 | 满足 | 命中分支直接 `return cached`，不触碰字典顺序 |
| R5 语义边界：淘汰竞争不影响解析结果 | 满足 | `_free_cache_entries()` 用 `try/except (KeyError, StopIteration)` 捕获空缓存与并发移除；`parse()` 始终返回 `parsed_result`，与淘汰结果无关；先淘汰后写入保证容量不越界 |
| R7 依赖与不相关行为不变 | 满足 | 无依赖声明改动；`purge()`、命中复用、正常结果与语法错误契约保留 |

## 3. 自愈修复记录

首次运行 `python3 -m unittest tests.test_parser tests.test_search` 失败（exit code 1，19 errors + 1 failure），根因为实现初版 `_free_cache_entries()` 使用 `self._CACHE.popitem(last=False)`：

- `dict.popitem()` 不接受关键字参数（`TypeError: dict.popitem() takes no keyword arguments`）。
- 即使无参调用，普通 `dict.popitem()` 也是 LIFO（弹出最新插入项），并非 FIFO。

修复为（仅 `jmespath/parser.py` 缓存逻辑）：

```python
def _free_cache_entries(self):
    try:
        oldest_key = next(iter(self._CACHE))
        del self._CACHE[oldest_key]
    except (KeyError, StopIteration):
        pass
```

普通 dict 保持插入顺序，`next(iter(_CACHE))` 得到最早插入的 key；`KeyError`/`StopIteration` 覆盖并发移除与空缓存，符合 R5。

修复后单测退出码 0（52 tests，1 skipped）。完整自愈记录见 `artifacts/dev-flow/ci-tests/recovery.jsonl`。

## 4. 结论

变更仅限允许文件，满足 R1–R7 与 AC-1–AC-7，无依赖或无关行为改动。rule_review 通过。
