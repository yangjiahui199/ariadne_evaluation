# unit_test 报告（attempt 0003）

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
....................................................s..
----------------------------------------------------------------------
Ran 55 tests in 0.249s

OK (skipped=1)
```

## 覆盖率（真实测量，无阈值）

覆盖口径取自项目配置 `.coveragerc`（`branch = True`，`include = jmespath/*`，`omit = tests/*`），命令：

```
coverage run --branch -m unittest tests.test_parser tests.test_search
coverage report
```

| 口径 | 值 |
| --- | --- |
| statement | 72.49% |
| branch | 51.69% |
| 总覆盖（statement+branch 合计） | 67.83% |

任务/计划未设定覆盖率阈值，因此仅如实报告真实覆盖率，不编造“达到某阈值”结论；无阈值可违反，`coverage_passed = true`（测量与报告已完成）。

## 说明

- 覆盖 `tests.test_parser`（含本轮新增 `test_cache_hit_reuses_same_object`、`test_purge_clears_entire_cache`，以及既有 FIFO/上限/命中不改序/竞态/并发用例与 `TestErrorMessages`）与 `tests.test_search`（未改动，验证不相关行为不变）。
- `Ran 55 tests`（较上一轮 53 条 +2 条本轮新增）、`OK`、退出码 `0`；1 个跳过为原有 skip，非新增失败。
- 本轮未改动 `jmespath/parser.py`；七项不变量（purge 清空、命中对象复用、正常解析结果、语法错误行为、竞态守卫、`_MAX_SIZE=512`、单条 FIFO 淘汰与命中不改序）经 review 与本次测试共同验证保持。
