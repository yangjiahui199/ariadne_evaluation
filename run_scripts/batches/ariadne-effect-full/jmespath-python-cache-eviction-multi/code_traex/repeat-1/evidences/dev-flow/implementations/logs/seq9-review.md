# implement seq 9 review

任务：在审核过的最新候选上完成 CI、AB、CD（seq 9）。
本 Node 为 implement，只负责落实本阶段实现 TODO；CI/AB/CD TODO 属于后续
ci_test / ab_validate / cd_release Node，不在本 Node 标记。

## 上游核对

- `artifacts/dev-flow/requirement-plans/result.json`：conclusion=succeeded，
  ab_required=true、cd_required=true。
- `artifacts/dev-flow/requirement-plans/gate.json`：conclusion=passed。
- `artifacts/dev-flow/requirement-plans/plan.json`：plan_action=updated，
  request_history seq 9 已应用；新增三条 TODO 的 kind 分别为
  ci（todo-ci-full-pipeline）、ab（todo-ab-experiment）、cd（todo-cd-release），
  均为后续 Node 职责，非本阶段实现 TODO。
- 既有五条本阶段实现/文档 TODO（todo-fix-cache-eviction、
  todo-implement-fifo-eviction、todo-preserve-cache-contracts、
  todo-cache-automated-regression、todo-cache-docs）均保留，无新增、修改或移除。

## 代码核对（todos_implemented / diff_valid / scope_valid）

- `jmespath/parser.py`：`parse` 先淘汰后写入；容量满时调用
  `_free_cache_entries`，返回 False（键已删除 / 迭代期间变更 / 缓存已空）时
  直接返回已解析结果且不写回缓存；`_free_cache_entries` 用 try/except 捕获
  StopIteration 与 RuntimeError，并以 `pop(oldest_key, None)` 处理已删除键。
  `_MAX_SIZE` 保持 512，`purge()` 仍为类方法清空 `_CACHE`，命中直接返回不调整
  顺序（FIFO 非 LRU）。docstring 已写明行为、边界与兼容例子。
- `tests/test_parser.py`：FIFO 顺序、容量有界、命中不调整顺序、空缓存 / 已删除键 /
  迭代变更 / 竞态不写缓存的可控 mapping 回归齐全，使用 try/finally 恢复 `_CACHE`、
  setUp/tearDown purge 隔离，无新增 skip、无放松断言、无真实外部服务。
- `CHANGELOG.rst`：1.0.1 缓存条目写明 FIFO 命中不提升优先级与淘汰失败不撑大缓存。
- 累计变更仍仅限 `jmespath/parser.py`、`tests/test_parser.py`、`CHANGELOG.rst`，
  符合 cstr-scope；依赖与不相关行为未变，符合 cstr-deps-unchanged。
- seq 9 约束 cstr-no-new-code：不新增功能或改动受评源码/测试/文档——本 Node 未做
  任何代码改动，符合。

## 快照重算（snapshot_recorded）

按 `artifacts/dev-flow/worktree/scope.json` 相同范围重算三组快照，与 seq 7/8 记录完全一致：

- source_snapshot = c63d90fd3aff55ba55bc65cc33783f35dacf5e5b0faa558beea9cbf005524e58
- test_snapshot   = 79534f5c8fc0991f5c8b80ab4e7256192613cf44d712b5cbe340c3d0071138d6
- review_snapshot = 65218816f02436a8e67541cffb9bb2d360bc3405ba84425535c6df08d44f4ec6

原始 CLI 响应保存于 logs/seq9-source-snapshot-raw.json、
seq9-test-snapshot-raw.json、seq9-review-manifest-now.json。

## 本地 UT

`python3 -m unittest tests.test_parser tests.test_search`：exit 0，
Ran 57 tests OK (skipped=1)。输出/退出码保存于
logs/unittest-seq9-output.txt、logs/unittest-seq9-exit.txt。

## 结论

seq 9 未新增本阶段实现 TODO，代码未变，现有实现仍覆盖全部五条本阶段
实现/文档 TODO。implementation_action=reused，invalidated_nodes 为空。
不标记 CI/AB/CD 完成。
