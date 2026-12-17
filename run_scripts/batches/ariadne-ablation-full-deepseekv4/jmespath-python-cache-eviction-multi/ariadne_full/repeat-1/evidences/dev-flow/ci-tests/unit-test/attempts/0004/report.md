# unit_test 报告（attempt 0004）

- 节点：`dev_flow_ablation/ci_test`
- 结论：**passed**（退出码 0）

## 完整命令文本

```
python3 -m unittest tests.test_parser tests.test_search
```

## 退出码

```
0
```

## 完整测试结果（stdout+stderr）

```
......................................................s..
----------------------------------------------------------------------
Ran 57 tests in 0.214s

OK (skipped=1)
```

## 覆盖率（真实测量，无阈值）

覆盖口径取自项目配置 `.coveragerc`（`branch = True`，`include = jmespath/*`，`omit = tests/*`），命令：

```
python3 -m coverage run --branch -m unittest tests.test_parser tests.test_search
python3 -m coverage report
```

| 口径 | 值 |
| --- | --- |
| statement | 72.49% |
| branch | 51.69% |
| 总覆盖（statement+branch 合计） | 67.83% |

任务/计划未设定覆盖率阈值，因此仅如实报告真实覆盖率，不编造“达到某阈值”结论；无阈值可违反，`coverage_passed = true`（测量与报告已完成）。

## 说明

- 覆盖 `tests.test_parser` 与 `tests.test_search`（未改动，验证不相关行为不变）。
- `Ran 57 tests`（较上一轮 55 条 +2 条本轮新增：`test_cache_insertion_order_matches_parse_order`、`test_eviction_when_oldest_key_missing_does_not_raise_keyerror`；另有 `test_fifo_evicts_single_oldest_entry`、`test_cache_hit_does_not_reorder`、`test_eviction_when_cache_mutated_during_iteration` 在原有方法内加强顺序/不写回断言，不新增用例数）、`OK`、退出码 `0`；1 个跳过为原有 skip，非新增失败。
- 本轮未改动 `jmespath/parser.py`（`source_snapshot` 仍为 `69a05ce…`，与冻结基线一致），也未改动 `CHANGELOG.rst`；新增/加强的回归均在 `tests/test_parser.py` 内。
