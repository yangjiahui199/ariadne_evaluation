# rule_review — 第 6 条：新增本需求的自动化回归（缓存顺序 + 模拟 KeyError/RuntimeError）

- 生成时间：2026-11-27T19:47:31Z
- 结论：passed（差异仅限允许范围，无违规）

## 范围与规则

按 `artifacts/dev-flow/worktree/scope.json` 的 review 范围（业务根 `.`，排除 `artifacts`、`.dev_sim_data`、`.trae`、`.codex`、`.claude`、`.code_flow`、`jmespath/__pycache__`、`tests/__pycache__`）核对当前候选变更。

任务规则：
- `cstr-scope`：允许改动仅限 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；
- `cstr-deps-unchanged`：保持依赖与构建配置不变；
- `cstr-verify-only`：本轮仅本地 review 与 `python3 -m unittest tests.test_parser tests.test_search`，不执行编译/部署/功能测试/AB/CD；
- `cstr-no-global-state-rewrite`：新增回归不改写测试全局状态（不直接改写类级 `Parser._CACHE`/`Parser._MAX_SIZE`）；
- `cstr-no-skip-no-relax-no-external`：不跳过旧用例、不放宽断言、不使用真实外部服务。

## 差异检查

`git diff HEAD --name-only` 显示受跟踪业务文件变更仅三项，全部落在允许范围：

- `jmespath/parser.py`（缓存逻辑）
- `tests/test_parser.py`（回归测试）
- `CHANGELOG.rst`（解析器说明）

未跟踪项仅为运行器/平台目录（`.claude/`、`.code_flow/`、`.codex/`、`.trae/`）与产物目录 `artifacts/`，均已在 review 范围内排除，不属受审业务文件。依赖与构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`MANIFEST.in`）无改动，符合 cstr-deps-unchanged。

对比 review 基线 `baseline.json`（adfc0f76…，59 项）与当前 review manifest（f5509772…，59 项），无新增/删除文件，仅 3 个文件内容变化：

| 文件 | 说明 |
| --- | --- |
| CHANGELOG.rst | Unreleased 三条（FIFO 保持容量、竞态优雅处理含 KeyError/RuntimeError、契约保持） |
| jmespath/parser.py | `_CACHE=OrderedDict()`、`_free_cache_entries` 用 `popitem(last=False)` + `try/except (KeyError, RuntimeError)` |
| tests/test_parser.py | 缓存顺序回归 + 模拟 KeyError/RuntimeError 回归 + purge/命中契约回归 |

## 语义复核（第 6 条：自动化回归）

### 缓存顺序回归（acc-cache-fifo-eviction / acc-cache-no-reorder-on-hit / acc-cache-order-regression）

`TestParserCaching` 中缓存顺序回归齐备且可由目标命令发现运行：

- `test_cache_evicts_oldest_entry`：超过 `_MAX_SIZE` 后缓存有界且最早插入项被淘汰（FIFO）；
- `test_cache_hit_does_not_change_eviction_order`：命中不调整淘汰顺序（FIFO 而非 LRU）；
- `test_cache_preserves_fifo_insertion_order`：显式断言 `OrderedDict` 键顺序为插入顺序（first/second/third）。

三者均不改写类级 `Parser._CACHE`/`Parser._MAX_SIZE`（仅读取或调用 `purge()` 复位），符合 cstr-no-global-state-rewrite。

### 模拟 KeyError/RuntimeError 回归（acc-keyerror-runtimeerror-simulated / acc-cache-eviction-deterministic-repro / acc-cache-eviction-no-rewrite）

`tests/test_parser.py` 新增确定性可控 mapping（`_ControllableCache(OrderedDict)`，`popitem` 前一次性 `_inject_race()`）及三个子类：

- `_KeyAlreadyDeletedCache`：`_inject_race` 直接 `raise KeyError`，模拟「键已删除」；
- `_CacheMutatedDuringIteration`：`_inject_race` 直接 `raise RuntimeError`，模拟「迭代期间缓存变更（dictionary changed size during iteration）」；
- `_CacheAlreadyEmpty`：`_inject_race` 执行 `self.clear()`，随后 `OrderedDict.popitem` 在空映射上抛 `KeyError`，模拟「缓存已空」。

三个 `test_eviction_race_*` 通过 `_make_small_cache_parser(cache_cls, size=2)` 经**实例属性**注入小固定缓存（`p._MAX_SIZE=2`、`p._CACHE=cache_cls()`），影子化类级默认值而不改写 `Parser._CACHE`/`Parser._MAX_SIZE`，无需清理、无全局副作用，符合 cstr-no-global-state-rewrite。三者断言 `parse()` 返回正常解析结果（`result.expression == 'c'`、`result.parsed == ast.field('c')`）且不把竞态传播给调用方；`test_eviction_race_cache_already_empty` 额外断言结果不重复写入缓存（`assertNotIn('c', p._CACHE)`）。源码中无 `mock.patch.object` 注入、无线程定时依赖残留；`test_thread_safety_of_cache`（真实多线程有界冒烟）为既有用例保留。无 skip/expectedFailure、无放宽断言、无真实外部服务，符合 cstr-no-skip-no-relax-no-external。

### 实现侧核对

`jmespath/parser.py` 的 `_free_cache_entries` 使用 `OrderedDict.popitem(last=False)` 单步原子淘汰（避免两步取键-删除的 KeyError），外包 `try/except (KeyError, RuntimeError)` 作为 no-op（覆盖键已删除/缓存已空两种 KeyError 与迭代期间缓存变更的 RuntimeError）；`parse()` 命中直接返回缓存同一对象、未命中写入后超限淘汰，`purge()` 仍为 `cls._CACHE.clear()`，`_MAX_SIZE=512` 不变。正常表达式与语法错误路径未被触及。`CHANGELOG.rst` 三条与实现一致。

## 结论

当前候选累计变更仅涉及允许目录（`jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 说明），无禁止文件、无依赖变更、无新增/删除文件；缓存顺序回归与模拟 KeyError/RuntimeError 回归齐备、确定性重现、不改写测试全局状态、不跳过旧用例/不放宽断言/不用真实外部服务。rule_review 通过。
