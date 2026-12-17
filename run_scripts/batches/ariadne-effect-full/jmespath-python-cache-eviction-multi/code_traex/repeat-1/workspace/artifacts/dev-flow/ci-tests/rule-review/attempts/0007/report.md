# rule_review (seq 9 — full CI)

- review_snapshot (当前): `65218816f02436a8e67541cffb9bb2d360bc3405ba84425535c6df08d44f4ec6`
- review_snapshot_generated_at: 2026-11-27T19:45:52Z（本轮重算，见 logs/review-snapshot-raw-0007.json）
- baseline_review_snapshot: `adfc0f769a8cd9d4b57ca8d7c460bb287cbe7f6462fd7ddf6c1007eb4a4a03fe`
  （artifacts/dev-flow/worktree/baseline.json）

## 范围

按 `artifacts/dev-flow/worktree/scope.json` 的 review 组：paths `["."]`，exclude 见 scope.json。
本轮三组快照重算与实现记录 seq 9 / 已有 CI seq 8 完全一致：

- source: `c63d90fd3aff55ba55bc65cc33783f35dacf5e5b0faa558beea9cbf005524e58`（entry_count 13）
- test:   `79534f5c8fc0991f5c8b80ab4e7256192613cf44d712b5cbe340c3d0071138d6`（entry_count 25）
- review: `65218816f02436a8e67541cffb9bb2d360bc3405ba84425535c6df08d44f4ec6`（entry_count 59）

## 差异核验

与基线 `adfc0f76…` 逐文件比对：entry_count 59 → 59，无新增、无删除文件。

仅以下三个文件内容变化（均在允许范围 cstr-scope 内）：

| 文件 | 基线 sha256 | 当前 sha256 | 类别 |
| --- | --- | --- | --- |
| `jmespath/parser.py` | bb0bd1e1… | d5e14f66… | 缓存逻辑 + Parser.parse docstring；删除已不再使用的 `import random` |
| `tests/test_parser.py` | 244ad8a4… | dd42a55b… | 缓存 FIFO 与模拟 KeyError/RuntimeError 回归 |
| `CHANGELOG.rst` | 1a555d4e… | 4559e1d8… | 缓存 FIFO/竞态容忍说明 |

## 规则核验

- 允许目录：仅 `jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst` 变更，均落在允许范围；无禁止文件、无受保护路径变更。
- 无新增/删除文件；依赖、构建配置、不相关行为均未改动（requirements.txt/setup.py/setup.cfg/tox.ini 等未变）。
- 代码语义：`parse` 先淘汰后写入，容量满且 `_free_cache_entries` 返回 False（竞态）时直接返回解析结果且不写缓存；`_free_cache_entries` 捕获 StopIteration/RuntimeError 并对已删除键返回 False，单条 FIFO 淘汰、命中不调整顺序（非 LRU）。符合 req-cache-eviction-race / req-cache-fifo-eviction。
- 测试卫生：tests/test_parser.py 用可控 mapping（dict 子类）确定性重现三类竞态；临时替换 `_CACHE` 用 try/finally 恢复；无新增 skip、无放松断言、无真实外部服务。
- 文档：Parser.parse docstring 与 CHANGELOG.rst 补充 FIFO 命中不提升优先级、淘汰失败返回结果且不写缓存、purge/命中复用/错误契约不变。

## 结论

无违规。规则 review 通过。
