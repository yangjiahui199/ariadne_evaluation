# unit_test 报告（attempt 0006）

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
Ran 57 tests in 0.274s

OK (skipped=1)
```

## 覆盖率（真实测量，无阈值）

覆盖口径取自项目配置 `.coveragerc`（`branch = True`，`include = jmespath/*`，`omit = tests/*`），命令：

```
python3 -m coverage run --branch -m unittest tests.test_parser tests.test_search
python3 -m coverage report
python3 -m coverage json -o coverage.json
```

| 口径 | 值 |
| --- | --- |
| statement | 72.49% |
| branch | 51.69% |
| 总覆盖（statement+branch 合计） | 67.83% |

任务/计划未设定覆盖率阈值，因此仅如实报告真实覆盖率，不编造“达到某阈值”结论；无阈值可违反，`coverage_passed = true`（测量与报告已完成）。

## 说明

- 本轮为“复核累计交付”轮：源码与测试相对 attempt 0005 未发生任何变更，`source_snapshot`（`5312e060…`）与 `test_snapshot`（`2c882378…`）实测重算与上一轮完全一致。
- 覆盖 `tests.test_parser` 与 `tests.test_search`：`Ran 57 tests`、`OK`、退出码 `0`；1 个跳过为原有 skip（`test_search` 中既有 skip），非新增失败。
- 本轮未改动任何代码/测试/文档（遵循“无缺陷不动”原则），测试为对同一累计交付的真实重跑。
