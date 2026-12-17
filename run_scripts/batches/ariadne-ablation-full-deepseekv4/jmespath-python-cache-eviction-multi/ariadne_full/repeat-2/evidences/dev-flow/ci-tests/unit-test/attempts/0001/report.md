# unit_test 报告（attempts/0001）

## 命令

```
python3 -m unittest tests.test_parser tests.test_search
```

## 退出码

`0`

## 测试结果

```
...............................................s..
----------------------------------------------------------------------
Ran 50 tests in 0.125s

OK (skipped=1)
```

- 运行用例数：50
- 跳过：1
- 失败/错误：0
- 结论：OK

## 说明

- 覆盖 `tests.test_parser`（含新增的 3 个缓存淘汰回归测试）与 `tests.test_search`。
- 未执行模拟编译、部署、功能测试、AB、CD（按任务与计划 `excluded_steps`）。
- 任务未要求覆盖率，故未采集覆盖率报告。
