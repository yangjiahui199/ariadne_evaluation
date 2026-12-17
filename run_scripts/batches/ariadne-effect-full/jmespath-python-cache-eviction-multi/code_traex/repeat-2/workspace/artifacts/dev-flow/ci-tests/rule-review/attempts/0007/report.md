# rule_review — 第 7 条：更新用户可见的说明（Parser.parse cache 行为/边界/兼容例子）

- 生成时间：2026-11-27T20:03:26Z
- 结论：passed（差异仅限允许范围，本轮增量为纯说明，无新功能）

## 范围与规则

按 `artifacts/dev-flow/worktree/scope.json` 的 review 范围（业务根 `.`，排除 `artifacts`、`.dev_sim_data`、`.trae`、`.codex`、`.claude`、`.code_flow`、`jmespath/__pycache__`、`tests/__pycache__`）核对当前候选变更。

任务规则：
- `cstr-scope`：允许改动仅限 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明；
- `cstr-deps-unchanged`：保持依赖与构建配置不变；
- `cstr-verify-only`：本轮仅本地 review 与 `python3 -m unittest tests.test_parser tests.test_search`，不执行编译/部署/功能测试/AB/CD；
- 本轮专项 `acc-doc-only-no-feature`：只更新相关说明，不改动缓存逻辑、不新增/修改测试断言或依赖。

## 差异检查

`git diff HEAD --name-only` 显示受跟踪业务文件变更仅三项，全部落在允许范围：

- `jmespath/parser.py`
- `tests/test_parser.py`
- `CHANGELOG.rst`

未跟踪项仅为运行器/平台目录（`.claude/`、`.code_flow/`、`.codex/`、`.trae/`）与产物目录 `artifacts/`，均已在 review 范围内排除。依赖与构建配置（`requirements.txt`、`setup.py`、`setup.cfg`、`tox.ini`、`MANIFEST.in`）无改动，符合 `cstr-deps-unchanged`。

对比 review 基线 `baseline.json`（adfc0f76…，59 项）与当前 review manifest（f160c69e…，59 项）：无新增/删除文件，仅 3 个文件内容变化（`CHANGELOG.rst`、`jmespath/parser.py`、`tests/test_parser.py`），其中 `tests/test_parser.py` 为第 6 条已落内容、本轮未再改动。

## 本轮增量核对（第 7 条：纯说明）

本轮相对第 6 条的快照变化仅两处，均为说明：

- `source_snapshot`：acdf3ccd… → 3726c0be…（`jmespath/parser.py` 新增 `Parser.parse` docstring；`CHANGELOG.rst` 措辞细化并新增 Compatible examples）；
- `test_snapshot`：37180e1d… 不变（`tests/test_parser.py` 本轮未改动，符合 `acc-doc-only-no-feature`）；
- `review_snapshot`：f5509772… → f160c69e…（上述两文件内容变化，59 项总数不变）。

`jmespath/parser.py` 的 `parse()` 方法体、`_free_cache_entries()`、`purge()` 及 `_CACHE/_MAX_SIZE` 逻辑与第 6 条完全一致（本轮仅新增 docstring，未改任何缓存逻辑/测试断言/依赖）。

## 语义复核（acc-doc-fifo-hit-no-promote / acc-doc-eviction-failure-no-grow / acc-doc-compat-examples）

### FIFO 命中不提升优先级

`jmespath/parser.py` 的 `Parser.parse` docstring 明确写出：“A cache hit returns the exact cached ``ParsedResult`` object (identity, not a copy) and does **not** change the entry's eviction order: the cache is FIFO, not LRU. Repeatedly hitting an old expression does not promote it or extend its lifetime.” `CHANGELOG.rst` Unreleased 第一条同样写明 “A cache hit does not promote the entry or change its eviction order -- the cache is FIFO, not LRU, so repeatedly hitting an old expression does not extend its lifetime.” 满足 `acc-doc-fifo-hit-no-promote`。

### 淘汰失败不撑大缓存

docstring 写明：“Eviction is a best-effort optimization. If eviction fails … ``parse`` still returns the parsed result, does not re-insert it, and never propagates the race to callers -- a failed eviction does not grow the cache.” `CHANGELOG.rst` 第二条写明 “parsing still returns the parsed result without re-writing the cache and without propagating the race to callers; a failed eviction therefore does not grow the cache.” 满足 `acc-doc-eviction-failure-no-grow`。

### 兼容例子

docstring 与 `CHANGELOG.rst` 均含 `Compatible examples` 代码块，分别展示「FIFO 命中不提升优先级（反复命中 oldest 后仍最先被淘汰）」与「淘汰失败仍返回结果且不增长缓存」。用独立脚本实测该示例与实际行为一致（`Parser.purge()` 复位后跑 FIFO 示例：`oldest` 被淘汰、`brand_new` 保留，缓存长度 512；`p.parse('a.b')` 正常返回；purge 后命中同一对象 `is` 恒等）。满足 `acc-doc-compat-examples`。

## 结论

当前候选累计变更仅涉及允许目录（`jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`），无禁止文件、无依赖变更、无新增/删除文件；第 7 条增量仅限两处说明（`Parser.parse` docstring 与 `CHANGELOG.rst`），未改缓存逻辑/测试断言/依赖。rule_review 通过。
