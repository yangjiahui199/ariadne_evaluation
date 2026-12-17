# unit_test — 本地验证报告（attempt 0012）

- executed_at: 2026-12-06T16:55:21Z（本地 2026-12-07 00:55:21 +0800）
- Python: `/usr/bin/python3`，`Python 3.11.2`
- baseline（HEAD）: `846618cadca93299e92f67492590a20f0a06790a`
- scope: 仅本地 UT，按 task 约束不执行编译/部署/功能测试/AB/CD。
- 前置：工作区已存在构建好的
  `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`，`unittest discover`
  直接加载 C 路径（本轮未重新编译）。

## 命令与退出码

```
python3 -m unittest discover -s simplejson/tests
EXIT_CODE=0
```

## 运行结果（verbatim）

```
...............................................................................sss............................................................................................sssssssssssssssssssss...ssss.......................
----------------------------------------------------------------------
Ran 227 tests in 0.499s

OK (skipped=30)
```

完整输出见 `unittest_discover.log`，退出码见 `unittest_discover.exit`。

## 结果说明

- 全量 227 项通过，退出码 0，`OK (skipped=30)`。
- `test_decimal.TestDecimal` 13 项全部 `ok`，其中新增 7 个用例
  （`test_decimal_precision`、`test_decimal_precision_nested`、
  `test_decimal_nonfinite_allow/_deny/_ignore/_nested/_key`）覆盖：
  - 有限精度/尾零（含嵌套 `[1.00, {"": 2.500}]`）；
  - 三种 non-finite 策略：`allow_nan=True`（NaN/sNaN→NaN/±Infinity）、
    默认 deny（ValueError）、`ignore_nan=True`（null 且覆盖 allow_nan）；
  - 嵌套列表与非有限 Decimal 键。
- 新增的 `_both_encoders` 辅助方法使 `unittest discover` 在 C 扩展可用时对
  新增用例分别跑默认 C 编码器与纯 Python 编码器（`_toggle_speedups(False)`，
  finally 中恢复），因此一次运行即覆盖两条编码路径。
- `skipped=30` 全部来自既有用例的环境门槛（`sys.gettotalrefcount` 需 debug
  build、heap type 需 Python 3.13+、子解释器需 Python 3.12+、`frozendict`
  不可用），与本变更无关，无一条来自 `test_decimal`。

## 结论

- `python3 -m unittest discover -s simplejson/tests` 退出码 0，227 项通过。
- unit_test: passed（本地验证范围；未执行编译/部署/功能测试/AB/CD）。
