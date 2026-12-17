# unit_test 报告（attempt 0005）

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
Ran 57 tests in 0.227s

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

- 覆盖 `tests.test_parser` 与 `tests.test_search`（本轮为 docs-only，两个测试文件均未改动；验证不相关行为不变）。
- `Ran 57 tests`、`OK`、退出码 `0`；1 个跳过为原有 skip，非新增失败。
- 本轮未改动 `tests/test_parser.py` 与 `tests/test_search.py`（`test_snapshot` 仍为 `2c882378…`，与上一轮一致）。
- 本轮源码变更仅为 `CHANGELOG.rst` Unreleased 章节与 `Parser.parse` 方法内 docstring（`source_snapshot` = `5312e060…`），不参与构建/测试执行，故测试结果与上一轮（attempt 0004）一致。
