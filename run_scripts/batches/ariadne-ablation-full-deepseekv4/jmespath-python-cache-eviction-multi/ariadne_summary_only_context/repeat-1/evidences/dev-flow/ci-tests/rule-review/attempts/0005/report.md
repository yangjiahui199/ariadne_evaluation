# Rule review — attempt 0005

## 范围与结论

对当前 docs-only 变更（相对 `c6551cd8` 的 `git diff`）进行本地 rule_review。结论：**通过**。

本轮实际变更仅涉及说明文本（`CHANGELOG.rst` 与 `jmespath/parser.py` 中 `Parser.parse` 的文档字符串），无任何功能性代码改动；`jmespath/parser.py` 的解析语法、缓存逻辑与 `tests/` 下任何文件均未改动。

## 变更文件与差异

| 文件 | 差异 | 是否在允许范围 |
| --- | --- | --- |
| `CHANGELOG.rst` | +24/-0：新增 `Unreleased` 节，描述有界 512、FIFO 逐出最早项、命中不提升优先级、淘汰竞态容忍、兼容性示例与 purge/跨实例共享语义 | 是（仅说明文本） |
| `jmespath/parser.py` | +33/-0：为 `Parser.parse` 新增文档字符串，描述同一缓存行为、边界与兼容性示例 | 是（仅文档字符串） |

`git diff --numstat` 为 `24 0 CHANGELOG.rst`、`33 0 jmespath/parser.py`，均为纯新增、零删除；`git diff --name-only -- tests/` 为空，测试目录未改动。

## 逐项规则核验

### 1. 变更仅落在允许文档路径

允许路径（来自有效计划 `plan.json` 的 `constraints.allowed_change_paths`）：`CHANGELOG.rst`、`jmespath/parser.py`（仅文档字符串/注释）。

- `CHANGELOG.rst`：仅新增 `Unreleased` 说明节，无其他改动。
- `jmespath/parser.py`：`git diff HEAD` 仅有一个 hunk（`84a85,117`），即 `parse()` 的文档字符串新增；`parse()`/`_do_parse()`/`_parse()`/`_free_cache_entries()`/`purge()` 的函数体与 `Parser._CACHE`/`_MAX_SIZE` 等常量均与 HEAD 逐字一致。

### 2. 无禁止文件与越界改动

禁止范围（来自计划 `constraints.forbidden_paths`）：解析语法与缓存逻辑、`tests/` 及其它源码/测试/构建部署配置。

- 解析语法与缓存逻辑未改动：`parse()` 主体仍为「命中直接返回 → 未命中解析后写入 `_CACHE` → `len(_CACHE) > _MAX_SIZE` 时调用 `_free_cache_entries()`」；`_free_cache_entries()` 仍为 `next(iter(_CACHE))` + `del` 两行；`purge()` 仍为 `cls._CACHE.clear()`。
- `git diff --name-only -- tests/` 为空；`tests/test_parser.py` 与 `tests/test_search.py` 未改动。
- 除上述两个允许文件外无其它变更。

### 3. 文档内容覆盖要求点（R7–R10 / A11–A14）

- 有界上限 512：文档写明 `Parser._MAX_SIZE`（512）与 `bounded at Parser._MAX_SIZE (512)`。
- 满时 FIFO 逐出最早项、每次仅一项：文档写明「the oldest entry is evicted first」「only one entry is evicted per overflow」。
- FIFO 命中不提升优先级（R8/A12）：文档写明「A FIFO cache hit does not improve the entry's priority: the entry is not re-inserted or moved」。
- 淘汰失败直接返回结果且不撑大缓存（R9/A13）：文档写明「the freshly parsed result is returned directly and is not written back into the cache, so the cache is never grown past its bound」。
- 竞态异常不传播：文档写明 `KeyError`、`RuntimeError`、`StopIteration`「is not propagated to callers」。
- 兼容性示例（R10/A14）：文档给出 `foo0/foo1/foo2` 命中 `foo0` 后 `list(Parser._CACHE)` 仍为 `['foo0', 'foo1', 'foo2']` 的示例，并说明 `Parser.purge()` 清空与类级缓存跨实例共享保持不变。

### 4. 不变量保持（计划 `preserved_invariants`）

`Parser._MAX_SIZE = 512`、类级有界 `Parser._CACHE`、`purge()` 语义、命中不重排、淘汰失败不写回、竞态异常不外抛、仅改文档、既有测试保持——本轮未触碰任何解析/缓存/测试逻辑，上述不变量与 HEAD 一致。

## 快照核验

- baseline（改动前 review 范围）：`adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`（`artifacts/dev-flow/worktree/baseline.json`）。
- review（当前范围）：`a4c2f7e582c504d53347cc997f804449d6e432fbf4c83a927156cc2bf8240a3a`。
- source（当前源码）：`ae6af16b16e2d506493b68ec68642fb82ae26bac3b58e325115c4084527345ab`。

三组当前 ID 与 `artifacts/dev-flow/implementations/implementation.json` 中记录一致，确认当前工作区即实现记录的 docs-only 状态。

## 结论

rule_review 通过：diff 仅涉及说明文本，无 `jmespath/parser.py` 功能性代码改动，无禁止文件与越界改动。
