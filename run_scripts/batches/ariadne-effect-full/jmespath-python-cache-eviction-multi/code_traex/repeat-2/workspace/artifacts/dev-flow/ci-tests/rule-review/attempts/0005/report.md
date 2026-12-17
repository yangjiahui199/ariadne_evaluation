# rule_review — 第 5 条：补充验收信息（淘汰竞争确定性重现）

- 生成时间：2026-11-27T19:23:00Z
- 结论：passed（差异仅限允许范围，无违规）

## 范围与规则

按 `artifacts/dev-flow/worktree/scope.json` 的 review 范围（业务根 `.`，排除 `artifacts`、`.dev_sim_data`、`.trae`、`.codex`、`.claude`、`.code_flow`、`jmespath/__pycache__`、`tests/__pycache__`）核对当前候选变更。

任务规则（`cstr-scope` / `cstr-deps-unchanged` / `cstr-verify-only`）：
- 允许改动仅限 `jmespath/parser.py` 的缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；
- 保持依赖（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini` 等）与不相关行为不变；
- 本轮验证仅做本地 review 与 `python3 -m unittest tests.test_parser tests.test_search`，不执行编译/部署/功能测试/AB/CD。

## 差异检查

`git status --porcelain` 与 `git diff HEAD --name-only` 显示受跟踪业务文件变更仅三项，全部落在允许范围：

- `jmespath/parser.py`（缓存逻辑）
- `tests/test_parser.py`（回归测试）
- `CHANGELOG.rst`（解析器说明）

未跟踪项仅为运行器/平台目录（`.claude/`、`.code_flow/`、`.codex/`、`.trae/`）与产物目录 `artifacts/`，均已在 review 范围内排除，不属受审业务文件。依赖与构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`MANIFEST.in`）无改动，符合 cstr-deps-unchanged。

对比 review 基线 `baseline.json`（adfc0f76…，59 项）与当前 review manifest（444b8bd6…，59 项），无新增/删除文件，仅 3 个文件内容变化：

| 文件 | 基线 sha256 | 当前 sha256 |
| --- | --- | --- |
| CHANGELOG.rst | 1a555d4e… | 39a8e1f7… |
| jmespath/parser.py | bb0bd1e1… | c6b88729… |
| tests/test_parser.py | 244ad8a4… | 995df6b7… |

## 语义复核（第 5 条补充验收信息：确定性重现淘汰竞争）

对照第 5 条新增/细化的验收点逐项复核：

### acc-cache-eviction-deterministic-repro（确定性重现，不依赖脆弱的线程定时）

本轮实现阶段已将 `tests/test_parser.py` 的三个淘汰竞态回归从 `mock.patch.object` 注入改写为确定性重现，`jmespath/parser.py` 与 `CHANGELOG.rst` 本轮未改：

- **小固定缓存确定触发淘汰**：新增 `_install_small_cache(cache_cls, size=2)` 临时把 `Parser._MAX_SIZE` 调为 2 并安装给定 cache 类，`finally` 恢复，使两次 parse 后第 3 次 parse 确定触发 `_free_cache_entries`，不依赖线程调度时序。
- **可控 mapping 稳定注入竞态**：新增 `_ControllableCache(OrderedDict)`（`popitem` 前一次性 `_inject_race()`）及三个子类：
  - `_OldestKeyAlreadyDeletedCache`（键已删除：先 `popitem(last=False)` 删除最老条目再淘汰）；
  - `_CacheMutatedDuringEviction`（迭代期间缓存变更：删除最老条目并插入无关条目）；
  - `_CacheAlreadyEmpty`（缓存已空：`clear()` 后 `popitem` 抛 `KeyError`）。
- 三个 `test_eviction_race_*` 断言 `parse()` 返回正常解析结果（`result.expression == 'c'`）、不传播异常、缓存保持有界；`test_eviction_race_cache_already_empty` 额外断言结果不重复写入缓存（`assertNotIn('c', Parser._CACHE)`）。
- 源码中已无 `mock.patch.object` 注入与线程定时依赖残留，`test_thread_safety_of_cache`（真实多线程有界冒烟）保留。

### acc-cache-eviction-no-error / acc-cache-eviction-no-rewrite（三种竞态优雅处理）

`jmespath/parser.py` 的 `_free_cache_entries` 使用 `OrderedDict.popitem(last=False)` 单步原子淘汰（覆盖「键已删除」，避免两步取键-删除的 KeyError），外包 `try/except KeyError` 作为 no-op（覆盖「迭代期间缓存变更」「缓存已经空」）；`parse()` 返回已解析结果、不重写缓存、不传播竞态。第 5 条未改此逻辑，三种竞态确定性回归覆盖该行为。

### 既有契约与范围保持

`Parser.purge()` 仍为 `cls._CACHE.clear()`、命中仍直接返回缓存同一对象、解析与语法错误逻辑未被触及；FIFO 有界淘汰（`_MAX_SIZE=512`）与契约回归（`test_cache_purge_clears_entire_cache`、`test_cache_hit_returns_same_object`、`test_cache_evicts_oldest_entry`、`test_cache_hit_does_not_change_eviction_order`）保持。本轮仅测试文件重写为确定性重现，无新增/删除文件、无依赖变更。

## 结论

当前候选累计变更仅涉及允许目录（`jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 说明），无禁止文件、无依赖变更、无新增/删除文件；第 5 条确定性重现验收已通过小固定缓存 + 可控 mapping 落实，不依赖脆弱的线程定时。rule_review 通过。
