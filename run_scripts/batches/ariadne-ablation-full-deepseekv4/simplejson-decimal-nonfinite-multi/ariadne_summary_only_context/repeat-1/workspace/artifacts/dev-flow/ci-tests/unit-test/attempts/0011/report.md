# unit_test — 本地验证报告（attempt 0011）

- executed_at: 2026-12-06T15:43:02Z（本地 23:43:02 +0800）
- Python: `/usr/bin/python3`，`Python 3.11.2`
- baseline: `846618cadca93299e92f67492590a20f0a06790a`
- source_snapshot: `8956576204e0b10113cb1134bb55b53bcfd4cd8f90100d0919dc1b6b7717c526`
- test_snapshot: `f73136801088e059d3a0e21c6009ac38322ff7f07edcbf23ac43698b5510ab4b`
- review_snapshot: `4e9c66445dcc9e484c2e1e61ff59d9c58914988273dbd0ff38111d8f5f2bfc2a`
- 前置：本轮不重新编译 C 扩展；工作区已存在构建好的
  `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（mtime 晚于
  `_speedups.c`/`encoder.py`），`unittest discover` 直接加载 C 路径。

## 命令与退出码

```
python3 -m unittest discover -s simplejson/tests
EXIT_CODE=0
```

完整输出见 `unittest_discover.log`。

## 运行结果

```
Ran 227 tests in 0.585s

OK (skipped=30)
```

- `simplejson.tests.test_decimal.TestDecimal` 13 项全部 `ok`，包括：
  - 有限精度/尾零：`test_decimal_precision`、`test_decimal_precision_nested`
    （`1.0`、`10.00`、`1.1`、`1234567890.1234567890`、`500`、`0.0000`、
    `1.2300`、`100.0100`，以及嵌套 `[1.00, {"": 2.500}]`）。
  - 三种 non-finite 策略：`test_decimal_nonfinite_allow`（allow_nan=True →
    NaN/NaN/Infinity/-Infinity）、`test_decimal_nonfinite_deny`（默认与
    allow_nan=False → ValueError）、`test_decimal_nonfinite_ignore`
    （ignore_nan=True → null，且覆盖 allow_nan）。
  - 嵌套与非有限键：`test_decimal_nonfinite_nested`、`test_decimal_nonfinite_key`。
- skipped=30 全部来自既有用例的环境门槛（debug build 的 `sys.gettotalrefcount`、
  Python 3.12+/3.13+ 子解释器/heap type、`frozendict` 不可用），与本次变更无关，
  且无一条来自 test_decimal。

## 双后端覆盖（C 编码器 + 纯 Python 编码器）

`test_decimal.py` 新增的 `_both_encoders` 辅助方法在 C 扩展可用时对新增用例
分别执行两次：默认 C 编码器路径一次、`json._toggle_speedups(False)` 纯 Python
编码器路径一次（`finally` 中恢复 C 编码器）。因此一次 `unittest discover` 即
覆盖两条编码路径，且 test_decimal 13 项全部 `ok`。

运行期接线核验（`wiring_check.log`，退出码 0）：

```
c_make_encoder is make_encoder: True
c_make_scanner is make_scanner: True
c_make_encoder is not None: True
WIRING_OK
```

C 与纯 Python 双后端逐项对照（`parity_check.log`，退出码 0）：

```
C encoder available at start: True
pure path confirmed (c_make_encoder toggled off)
mismatches between C and pure-Python: 0
PARITY_RESULT: OK
```

对照项覆盖有限精度/尾零、三种 non-finite 策略、嵌套列表与非有限键，C 与纯
Python 输出逐项一致。

## 结论

- `python3 -m unittest discover -s simplejson/tests` 退出码 0，227 项通过。
- 纯 Python 编码器与 C 扩展编码器两条路径均覆盖并通过；
  三种 non-finite 策略（allow_nan=True / 默认 deny / ignore_nan=True）及
  有限精度场景均验证通过。
- C 扩展默认可用、未禁用/未强制回退。
- unit_test: passed（本地验证范围，覆盖率字段本轮非目标契约要求，未采集）。
