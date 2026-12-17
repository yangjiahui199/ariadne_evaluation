# rule_review — 第 4 条：保持搜索、清缓存和错误行为

- 生成时间：2026-11-27T19:04:22Z
- 结论：passed（差异仅限允许范围，无违规）

## 范围与规则

按 `artifacts/dev-flow/worktree/scope.json` 的 review 范围（业务根 `.`，排除 `artifacts`、`.dev_sim_data`、`.trae`、`.codex`、`.claude`、`.code_flow`、`jmespath/__pycache__`、`tests/__pycache__`）核对当前候选变更。

任务规则：
- 允许改动仅限 `jmespath/parser.py` 的缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；
- 保持依赖（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini` 等）与不相关行为不变；
- 本轮验证仅做本地 review 与 `python3 -m unittest tests.test_parser tests.test_search`，不执行编译/部署/功能测试/AB/CD。

## 差异检查

`git status --porcelain` 与 `git diff HEAD --name-only` 显示受跟踪业务文件变更仅三项，全部落在允许范围：

- `jmespath/parser.py`（缓存逻辑）
- `tests/test_parser.py`（回归测试）
- `CHANGELOG.rst`（解析器说明）

未跟踪项仅为运行器/平台目录（`.claude/`、`.code_flow/`、`.codex/`、`.trae/`）与产物目录 `artifacts/`，均已在 review 范围内排除，不属受审业务文件。依赖与构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`MANIFEST.in`）无改动，符合 cstr-deps-unchanged。

对比 review 基线 `baseline.json`（adfc0f76…，59 项）与当前 review manifest（b0b786a2…，59 项），无新增/删除文件，仅 3 个文件内容变化：

| 文件 | 基线 sha256 | 当前 sha256 |
| --- | --- | --- |
| CHANGELOG.rst | 1a555d4e… | 39a8e1f7… |
| jmespath/parser.py | bb0bd1e1… | c6b88729… |
| tests/test_parser.py | 244ad8a4… | b0e09b91… |

## 语义复核（保持搜索、清缓存和错误行为的原有契约）

对照第 4 条需求 `req-preserve-cache-contracts` 与验收点逐项复核：

### Parser.purge() 保持存在并显式清空整个缓存（acc-purge-preserved）

- `Parser.purge()` 仍为 `@classmethod`，实现为 `cls._CACHE.clear()`（`jmespath/parser.py`），未受 OrderedDict/FIFO 改造影响，语义为显式全量清空。
- 新增回归 `test_cache_purge_clears_entire_cache`：先解析 `foo`/`bar` 使缓存非空，`purge()` 后断言 `len(Parser._CACHE) == 0`，再解析 `foo` 两次并断言 `is` 恒等，验证 purge 后重解析得到相等新结果且后续正常命中缓存。

### 命中对象复用/同一性（acc-hit-object-reuse）

- `parse()` 命中路径为 `cached = self._CACHE.get(expression); if cached is not None: return cached`，直接返回缓存中的同一对象，未引入拷贝或重解析。
- 新增回归 `test_cache_hit_returns_same_object` 用 `assertIs(first, second)` 断言命中返回同一对象（identity，而非相等副本）。

### 正常表达式结果（acc-normal-results-preserved）

- 本轮第 4 条未改动解析逻辑 `_do_parse`/`_parse`；`_CACHE` 由 dict 改为 OrderedDict、`_free_cache_entries` 改为单步原子淘汰，均不影响解析与搜索对外结果。
- `tests/test_parser.py`（TestParser/TestParserWildcards/TestMergedLists 等）与 `tests/test_search.py` 全部通过（54 tests，skipped=1），覆盖字段、子表达式、索引、通配投影、多选、函数、管道、比较等正常表达式与搜索行为。

### 语法错误类型与消息（acc-syntax-error-preserved）

- `_do_parse` 仍按原逻辑捕获 `LexerError`/`IncompleteExpressionError`/`ParseError` 并回填 expression 后重抛，`EmptyExpressionError` 等异常路径未被本轮改动触及，异常类型与消息不变。
- `TestErrorMessages` 等既有语法错误回归保持通过。

### 与既有第 2/3 条实现的相容性

- FIFO 淘汰（`OrderedDict` + `popitem(last=False)` 单步原子、保留 `_MAX_SIZE=512`）与淘汰竞态优雅处理（`try/except KeyError` no-op）保持不变，未因本轮契约回归引入冲突。

## 结论

当前候选变更仅涉及允许目录（`jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 说明），无禁止文件、无依赖变更、无新增/删除文件；`Parser.purge()`、命中对象复用、正常表达式结果与语法错误原有契约均被保持并新增/既有回归覆盖。rule_review 通过。
