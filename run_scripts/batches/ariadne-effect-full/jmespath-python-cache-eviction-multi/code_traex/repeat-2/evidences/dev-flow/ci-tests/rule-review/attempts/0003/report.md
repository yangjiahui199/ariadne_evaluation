# rule_review — 第 3 条：正确处理淘汰时的竞争

- 生成时间：2026-11-27T18:50:19Z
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

未跟踪项仅为运行器/平台目录（`.claude/`、`.code_flow/`、`.codex/`、`.trae/`）与产物目录 `artifacts/`，均已在 review 范围内排除，不属受审业务文件。依赖与构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`MANIFEST.in`）无改动，符合 cstr-deps-unchanged。

对比 review 基线 `baseline.json`（adfc0f76…，59 项）与当前 review manifest（d6a39148…，59 项），无新增/删除文件，仅 3 个文件内容变化：

| 文件 | 基线 sha256 | 当前 sha256 |
| --- | --- | --- |
| CHANGELOG.rst | 1a555d4e… | 125ab2db… |
| jmespath/parser.py | bb0bd1e1… | c6b88729… |
| tests/test_parser.py | 244ad8a4… | e3b05977… |

## 语义复核（淘汰竞态优雅处理）

- `_free_cache_entries()` 由「`next(iter(...))` 取键 + `del` 删键」两步改为 `self._CACHE.popitem(last=False)` 单步原子淘汰最早插入项。`popitem` 是单个操作，不存在「先取最老键、再删除」的中间态，因此并发下另一执行者已删除最老键（键已删除）不会触发 `KeyError`；淘汰期间缓存发生变更（迭代期间变更）时，`popitem` 也只按当前状态弹出当前最老一条，语义正确。
- `popitem(last=False)` 外包 `try/except KeyError`：若淘汰执行时缓存已被并发清空（缓存已经空），`popitem` 抛出的 `KeyError` 被捕获作为 no-op，不向调用方传播。
- `parse()` 在未命中时先 `_do_parse` 得到 `parsed_result`，随后写入缓存；`_free_cache_entries()` 只负责淘汰、绝不重新写入任何条目，因此竞态发生时「本次结果不再被重复写入缓存」成立；无论淘汰是否发生竞态，`parse()` 始终 `return parsed_result`，返回已正常解析的结果，竞态不传播给调用方。
- `_MAX_SIZE = 512` 与 FIFO 单步淘汰语义不变（第 2 条实现保留）；`purge()` 仍为显式全量清空，语义未变。

## 结论

当前候选变更仅涉及允许目录，无禁止文件、无依赖变更、无新增/删除文件；淘汰竞态通过单步原子 `popitem(last=False)` + `KeyError` 捕获优雅处理，解析结果与对外语义不受影响。rule_review 通过。
