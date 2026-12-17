# seq 7 本地 review（文档更新）

## 变更范围

本 task 为文档更新（req-cache-docs）。实际改动仅两处、均为用户可见说明：

1. `jmespath/parser.py`：为 `Parser.parse` 新增 docstring，说明缓存的新行为、边界与兼容例子。
   - 行为：类级 `Parser._CACHE` 有界 FIFO（默认 `_MAX_SIZE=512`），命中复用同一 `ParsedResult` 对象。
   - 边界：命中不改变淘汰顺序（非 LRU，命中不把条目移到队尾）；容量满时仅淘汰最早插入一项；淘汰失败（键已删除/迭代期间变更/缓存已空）直接返回已解析结果且不写缓存，缓存不撑大、竞态不传播。
   - 兼容例子：命中返回同一对象（身份保留）、`Parser.purge()` 清空后可重新累积、正常表达式与顶层 `search` 结果不变、`LexerError`/`IncompleteExpressionError`/`ParseError` 契约不变。
2. `CHANGELOG.rst`：扩展 1.0.1 缓存条目，明确写出 FIFO 命中不提升优先级（命中不提升条目、非 LRU）与淘汰失败返回结果且缓存不超过 `_MAX_SIZE`、竞态不传播。

## 范围核验

- 仅 `CHANGELOG.rst` 与 `jmespath/parser.py` 两文件发生变化（seq6→seq7 review manifest 比对：changed=[CHANGELOG.rst, jmespath/parser.py]，无新增/删除）。
- 未改动 `tests/test_parser.py`、依赖文件或任何缓存行为/测试断言，符合 cstr-scope、cstr-deps-unchanged、cstr-docs-only。

## 测试

- 命令：`python3 -m unittest tests.test_parser tests.test_search`
- 退出码：0
- 结果：`Ran 57 tests in 0.140s` / `OK (skipped=1)`

## 快照

- source_snapshot: `c63d90fd3aff55ba55bc65cc33783f35dacf5e5b0faa558beea9cbf005524e58`
- test_snapshot: `79534f5c8fc0991f5c8b80ab4e7256192613cf44d712b5cbe340c3d0071138d6`（无测试改动，未变）
- review_snapshot: `65218816f02436a8e67541cffb9bb2d360bc3405ba84425535c6df08d44f4ec6`
