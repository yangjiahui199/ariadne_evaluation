# rule_review — 第 8 条：复核累计交付（Parser.parse cache 改动/边界/回归/说明一致性）

- 生成时间：2026-11-27T20:19:02Z
- 结论：passed（累计变更仅限允许范围，实现/回归/说明一致，无缺陷，未新增功能）

## 范围与规则

按 `artifacts/dev-flow/worktree/scope.json` 的 review 范围（业务根 `.`，排除 `artifacts`、`.dev_sim_data`、`.trae`、`.codex`、`.claude`、`.code_flow`、`jmespath/__pycache__`、`tests/__pycache__`）核对当前候选累计变更。

任务规则（来自 `requirement-plans/plan.json` 的 `constraints`）：
- `cstr-scope`：允许改动仅限 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；
- `cstr-deps-unchanged`：保持依赖与构建配置不变；
- `cstr-verify-only`：本轮仅本地 review 与 `python3 -m unittest tests.test_parser tests.test_search`，不执行编译/部署/功能测试/AB/CD；
- `cstr-no-global-state-rewrite` / `cstr-no-skip-no-relax-no-external`：回归不改写类级全局状态、不跳过旧用例、不放宽断言、不使用真实外部服务。

## 差异检查

`git diff HEAD --name-only` 显示受跟踪业务文件变更仅三项，全部落在允许范围：

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

未跟踪项仅为运行器/平台目录（`.claude/`、`.code_flow/`、`.codex/`、`.trae/`）与产物目录 `artifacts/`，均已在 review 范围内排除。依赖与构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`MANIFEST.in`）无改动，符合 `cstr-deps-unchanged`。

对比 review 基线 `baseline.json`（adfc0f76…，59 项）与当前 review manifest（f160c69e…，59 项）：无新增/删除文件，仅 3 个文件内容变化（`CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py`）。

当前三组快照与 `implementations/implementation.json` / 上一轮 `ci-tests/ci.json` 记录完全一致：
- `source_snapshot`：3726c0beb373374bbe2ff0981117b0c8dc38681c34a659b5da588569cee4564a（entry_count=14）
- `test_snapshot`：37180e1d3f15247d674d39185ae59d3cb151b43cc0cc87cd6c14360a49ae5ace（entry_count=25）
- `review_snapshot`：f160c69e46b8b75269aa70f984038f8d35bfccd843e25849d12b809d72db56ab（entry_count=59）

本轮为纯 review 复核，未修改任何源码/测试/说明。

## 逐项一致性核对

### jmespath/parser.py 缓存逻辑（req-cache-fifo-eviction / req-cache-eviction-race / req-preserve-cache-contracts）

- `_CACHE = OrderedDict()`，`_MAX_SIZE = 512` 不变。
- `parse()` 命中直接 `return cached`（对象复用，同一性），未命中先 `_do_parse` 再 `self._CACHE[expression] = parsed_result`，随后 `if len(self._CACHE) > self._MAX_SIZE: self._free_cache_entries()` —— 每次超限只调用一次淘汰，逐条淘汰最旧项，不大量清空。
- `_free_cache_entries()` 改为 `self._CACHE.popitem(last=False)`（单步原子取出最早插入项，避免两步「读键再删」的 KeyError 竞态），并 `try/except (KeyError, RuntimeError)` 优雅处理键已删除、缓存已空（KeyError）与迭代期间缓存变更（RuntimeError, "dictionary changed size during iteration"）三种竞态；发生竞态时 `parse()` 仍返回已正常解析的 `parsed_result`、不再重复写入、不向调用方传播异常。
- `purge()` 仍为 `cls._CACHE.clear()`，显式清空整个缓存；命中返回同一对象、正常表达式与语法错误路径均未改动。
- `Parser.parse` 新增 docstring 仅作说明，与实际行为一致（FIFO 命中不提升优先级、淘汰失败不撑大缓存、两个兼容例子）。

### tests/test_parser.py 回归（req-cache-eviction-race / req-cache-fifo-eviction / req-preserve-cache-contracts）

- 缓存顺序回归：`test_cache_evicts_oldest_entry`（最早插入项优先淘汰）、`test_cache_hit_does_not_change_eviction_order`（命中不调整淘汰顺序，FIFO 而非 LRU）、`test_cache_preserves_fifo_insertion_order`（FIFO 插入顺序）。
- 契约回归：`test_cache_purge_clears_entire_cache`（purge 显式清空后重新 parse 且命中同一对象）、`test_cache_hit_returns_same_object`（is 恒等）。
- 竞态回归采用确定性重现：`_ControllableCache`（OrderedDict 子类，popitem 前注入一次竞态）及其子类 `_KeyAlreadyDeletedCache`（raise KeyError，键已删除）、`_CacheAlreadyEmpty`（清空后自然 KeyError，缓存已空）、`_CacheMutatedDuringIteration`（raise RuntimeError，迭代期间变更）；`_make_small_cache_parser` 经实例属性注入 `p._MAX_SIZE=2`/`p._CACHE`，不改写类级 `Parser._CACHE`/`Parser._MAX_SIZE`，符合 `cstr-no-global-state-rewrite`；三个 `test_eviction_race_*` 断言 parse 返回正常结果、不传播异常、不重复写入缓存。
- 未新增 skip/expectedFailure、未降低断言、未使用真实外部服务，符合 `cstr-no-skip-no-relax-no-external`。

### CHANGELOG.rst 与 Parser.parse docstring（req-doc-cache-behavior）

- `CHANGELOG.rst` 新增 `Unreleased` 三条条目：FIFO 保持有界容量（默认 512、命中不提升优先级/不延长生命周期）；淘汰竞态优雅处理（KeyError/RuntimeError，失败不撑大缓存）；缓存改造保持 purge/命中对象复用/正常结果/语法错误原有契约；并附 `Compatible examples` 代码块。
- docstring 与 CHANGELOG 措辞一致，示例与实际行为一致，仅说明不改行为，符合 `acc-doc-only-no-feature`。

## 结论

累计变更仅涉及允许目录（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`），无禁止文件、无依赖变更、无新增/删除文件；实现、边界、回归测试与说明相互一致，未发现缺陷；本轮未新增功能或改动。rule_review 通过。
