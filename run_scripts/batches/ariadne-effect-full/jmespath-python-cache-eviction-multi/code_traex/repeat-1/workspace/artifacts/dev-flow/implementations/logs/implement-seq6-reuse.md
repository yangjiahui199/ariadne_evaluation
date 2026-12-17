# implement 节点 seq 6（新增本需求的自动化回归）复核记录

- checked_at: 2026-11-27T18:55:36Z
- plan_action: reused（当前测试已覆盖本次新增需求，无需新增代码差异）

## 上游前置

- prepare: result.json conclusion=succeeded；installation.json cli.snapshot_supported=true、三处 skill installed=true。
- requirement-plans: result.json conclusion=succeeded、gate passed；plan.json 已纳入 seq 6 的
  req-cache-automated-regression 与 todo-cache-automated-regression，并声明 invalidated_nodes=["implement","ci_test"]。

## 本次 task 结论

task 要求：为 Parser.parse cache 补上可由 `python3 -m unittest tests.test_parser tests.test_search`
实际发现并运行的回归；在 tests/test_parser.py 增补缓存顺序（FIFO）与模拟 KeyError/RuntimeError 的回归，
不改写测试全局状态，不跳过旧用例、不放松断言、不用真实外部服务；完成后本地 review 并执行上述 unittest、
保存命令/退出码/结果；只 review 与 UT，不编译/部署/功能测试/AB/CD。

当前 tests/test_parser.py 已存在全部所需回归（由 seq 1-4 实现），且经 `python3 -m unittest tests.test_parser`
逐项确认被 unittest 发现并运行通过。本次需求是同一批代码/测试的正式化需求，代码已满足，故复用现有实现，不制造新差异。

## 需求→测试映射核验

- acc-regression-cache-order（缓存顺序 FIFO，可由 unittest 发现运行）：
  - test_cache_evicts_oldest_entry_in_fifo_order（容量满时仅淘汰最早插入项、不批量清空）
  - test_cache_is_bounded_to_max_size（容量有界，不超过 _MAX_SIZE）
  - test_cache_hit_does_not_change_eviction_order（命中不调整淘汰顺序）
- acc-regression-simulated-errors（模拟 KeyError/RuntimeError，可由 unittest 发现运行）：
  - test_free_cache_entries_tolerates_already_deleted_key（StaleKeyCache 产出已删除键；旧 `del` 语义会抛 KeyError，
    现 pop(key, None) 返回 None → 返回 False，不向调用方抛异常）
  - test_free_cache_entries_tolerates_iteration_change（RacingCache.__iter__ 抛 RuntimeError，被捕获返回 False）
  - test_free_cache_entries_tolerates_empty_cache（空缓存不抛 StopIteration）
  - test_race_during_eviction_returns_result_without_caching（竞态时仍返回已解析结果且不写缓存）
- acc-regression-test-hygiene（不改写测试全局状态、不跳过/不放松/不外部服务）：
  - 临时替换 parser.Parser._CACHE 的用例均在 try/finally 中恢复原对象
  - TestParserCaching 用 setUp/tearDown 的 Parser.purge() 隔离
  - 无新增 @unittest.skip；唯一 skipped=1 为 tests/test_search.py 既有的 long() 兼容跳过，与本次无关
  - 无弱化断言、无真实外部服务调用（仅本地 dict 子类模拟）
- acc-regression-unittest-green：`python3 -m unittest tests.test_parser tests.test_search` 实际发现并运行这些回归且全部通过。

## 复核证据

- 源码/测试/评审快照重算，与既有记录一致（工作区自 seq 4 以来未变化）：
  - source_snapshot=d50237c8b8c9c7b762473abe0092a873e89488a403bdcb500a6b6e2f2b9fc3f5
  - test_snapshot=79534f5c8fc0991f5c8b80ab4e7256192613cf44d712b5cbe340c3d0071138d6
  - review_snapshot=50a522ace7f82eb0124215555ca56ca8599fc7aa6f1ed4ff780b2b88d93cbed9
- 原始 CLI 响应保存于 logs/seq6-source-snapshot-raw.json、seq6-test-snapshot-raw.json、seq6-review-manifest-now.json。
- UT 重新执行（logs/unittest-seq6-output.txt、unittest-seq6-exit.txt）：
  - 命令: `python3 -m unittest tests.test_parser tests.test_search`
  - 退出码: 0
  - 结果: `Ran 57 tests in 0.118s` / `OK (skipped=1)`
- git diff 仍仅 jmespath/parser.py、tests/test_parser.py、CHANGELOG.rst 三个允许文件，与 changes.diff 一致（sha256 相同）。

## 门禁

四项实现门禁全部 passed，见 implementations/gate.json。
