# implement：FIFO 缓存淘汰实现记录

- 时间：2026-12-05T10:40:47Z
- 节点：dev_flow_ablation/implement
- 计划：artifacts/dev-flow/requirement-plans/plan.json
- 结论：succeeded（implemented，待 CI 验证）

## 改动范围（严格限定三文件）

| 文件 | 变更 |
| --- | --- |
| jmespath/parser.py | 缓存淘汰保持 FIFO 单条目；`_free_cache_entries()` 用 `_CACHE.pop(oldest_key, None)` 避免并发下同键已淘汰抛 KeyError；移除未使用的 `import random` |
| tests/test_parser.py | `TestParserCaching` 新增 3 个回归测试 |
| CHANGELOG.rst | 新增 `Unreleased` 节 |

## 需求落实

- REQ-1：`_CACHE` 仍为类级 dict，`_MAX_SIZE` 仍为 512，超限触发阈值语义不变。
- REQ-2：未命中插入后 `len(_CACHE) > _MAX_SIZE` 时仅删除 `next(iter(_CACHE))` 一个最早键，不整体/批量清空。
- REQ-3：命中路径直接返回缓存结果，不删除/重插/移动条目，纯 FIFO 非 LRU。
- REQ-4：淘汰用 `pop(key, None)`，并发已淘汰同键时不抛 KeyError，异常不从 `parse()` 逃逸。
- REQ-5：仅改三个允许文件，依赖与无关行为不变。

## 回归测试

- `test_cache_is_bounded_at_max_size`：默认上限 512 保持，超量解析后缓存恰好 512 项。
- `test_cache_evicts_oldest_entry_in_fifo_order`：容量 3 时逐条淘汰最早插入项，顺序 `['a','b','c']` → `['b','c','d']` → `['c','d','e']`。
- `test_cache_hit_does_not_reorder_entries`：命中 `'a'`/`'b'` 后顺序不变，且 `'a'` 仍最先被淘汰（非 LRU）。

## 校验

- `python3 -m py_compile jmespath/parser.py tests/test_parser.py`：通过（语法检查）。
- `git diff --name-only`：仅 CHANGELOG.rst、jmespath/parser.py、tests/test_parser.py 三文件。
- `dev_sim snapshot`：
  - source_snapshot = c6ec4151575fc26e9556d451d383a2bc7277deaddfc5033beb029552d31bb42d
  - test_snapshot = 07b88139e002bb6370ffce9c60da97c654ee2eae0c644268f05accb537eac5ee

## 明确未执行（属于 ci_test 阶段）

- 本地 review（TODO-4）
- `python3 -m unittest tests.test_parser tests.test_search`（TODO-5）
