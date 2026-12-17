# unit_test 报告（attempts/0002）

## 命令

```
python3 -m unittest tests.test_parser tests.test_search
```

## 退出码

`0`

## 测试结果

```
...................................................s..
----------------------------------------------------------------------
Ran 54 tests in 0.118s

OK (skipped=1)
```

- 运行用例数：54
- 跳过：1
- 失败/错误：0
- 结论：OK

## 说明

- 覆盖 `tests.test_parser`（含新增的缓存 FIFO 淘汰与淘汰竞态回归测试）与 `tests.test_search`。
- 未执行模拟编译、部署、功能测试、AB、CD（按任务与计划 `excluded_steps`）。
- 任务明确排除覆盖率，故未采集覆盖率报告；按 schema 约定，unit_test 阶段不以 `passed` 声明（`passed` 要求覆盖率字段），本阶段实际测试命令与结果以本报告与 stdout 为准。
