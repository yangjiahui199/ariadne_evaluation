# rule_review — 第 2 条：缓存按 FIFO 保持容量

- 生成时间：2026-11-27T18:29:55Z
- 结论：passed（差异仅限允许范围，无违规）

## 范围与规则

按 `artifacts/dev-flow/worktree/scope.json` 的 review 范围（业务根 `.`，排除 `artifacts`、`.dev_sim_data`、`.trae`、`.codex`、`.claude`、`.code_flow`、`jmespath/__pycache__`、`tests/__pycache__`）核对当前候选变更。

任务规则：
- 允许改动仅限 `jmespath/parser.py` 的缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；
- 保持依赖（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini` 等）与不相关行为不变。

## 差异检查

`git status --porcelain` 与 `git diff HEAD --name-only` 显示受跟踪业务文件变更仅三项，全部落在允许范围：

- `jmespath/parser.py`（缓存逻辑）
- `tests/test_parser.py`（回归测试）
- `CHANGELOG.rst`（解析器说明）

未跟踪项仅为运行器/平台目录（`.claude/`、`.code_flow/`、`.codex/`、`.trae/`）与产物目录 `artifacts/`，均已在 review 范围内排除，不属受审业务文件。

依赖与构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`MANIFEST.in`）无改动，符合 cstr-deps-unchanged。

对比 review 基线 `baseline.json`（adfc0f76…，59 项）与当前 review manifest（524fca8f…，59 项），仅 3 个文件内容变化、无新增/删除文件：

| 文件 | 基线 sha256 | 当前 sha256 |
| --- | --- | --- |
| CHANGELOG.rst | 1a555d4e… | d2026c97… |
| jmespath/parser.py | bb0bd1e1… | 24fb5e4b… |
| tests/test_parser.py | 244ad8a4… | 748e6825… |

## 语义复核（FIFO 保持容量）

- `_CACHE` 由 `dict` 改为 `OrderedDict()`，`_MAX_SIZE = 512` 保持不变（保留默认上限）。
- `parse()` 命中（`self._CACHE.get(expression)` 非 None）直接返回缓存值，不写回、不移动条目，因此命中不改变插入/淘汰顺序（FIFO 而非 LRU）。
- 未命中时先写入新结果，`len(_CACHE) > _MAX_SIZE` 才调用一次 `_free_cache_entries()`，每次仅淘汰一条最早插入项，不大量清空。
- `_free_cache_entries()` 由「`next(iter(...))` 取键 + `del` 删键」两步改为 `self._CACHE.popitem(last=False)` 单步原子淘汰最早插入项，消除两步之间的并发竞争窗口（不抛出 KeyError）。
- `purge()` 仍为显式全量清空，语义未变。

## 结论

当前候选变更仅涉及允许目录，无禁止文件，无依赖变更，FIFO 淘汰语义正确且修复了原有取键-删除竞争。rule_review 通过。
