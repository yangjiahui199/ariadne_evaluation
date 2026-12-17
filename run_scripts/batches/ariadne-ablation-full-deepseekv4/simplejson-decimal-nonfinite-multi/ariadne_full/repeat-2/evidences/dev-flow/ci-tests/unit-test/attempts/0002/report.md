# unit_test 执行结果（attempt 0002）

结论：**通过**（exit_code=0，真实覆盖率已生成并核验）。

## 命令与结果

```bash
python3 -m unittest discover -s simplejson/tests
```

```
Ran 229 tests in 0.602s

OK (skipped=30)
```

- 退出码：0（全部通过）。
- 30 个 skip 为套件中与运行环境/可选依赖相关的既有跳过（非本修复引入的失败）。
- 相对 attempt 0001（226 tests），本次多出 3 个用例，为增补的嵌套结构非有限 Decimal 用例（AC-11）。

## 真实覆盖率（coverage.py 7.17.5，含 branch）

覆盖范围：`simplejson` 包内 Python 源码，排除 `simplejson/tests/*`（见 `coverage_scope.json`）。测量命令对全量套件（C 后端 + `NoExtensionTestSuite` 纯 Python 后端各一遍）执行，共 464 tests：

```bash
python3 -m coverage run --source=simplejson --branch --omit='simplejson/tests/*' \
  -m simplejson.tests._cibw_runner .
# Ran 464 tests in 3.792s  OK (skipped=71)
```

| 口径 | 数值 | 分子/分母 |
| --- | --- | --- |
| statement | 83.57% | 829 / 992 |
| line | 83.57% | 829 / 992 |
| branch | 86.42% | 420 / 486 |

- 原始报告：`coverage_report.txt`、`coverage.json`、`.coverage`（数据文件）、`htmlcov/index.html`。
- 计划未设定覆盖率阈值；本报告按真实测量口径报告，不编造“达到某阈值”，也未缩小统计 scope（`ordered_dict.py`/`tool.py` 未被 UT 触达，如实计 0%，保留在分母中）。

## C 编码器启用与接线核验（AC-10 / REQ-8 / CON-3）

```python
import simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
assert simplejson.encoder.c_make_encoder is make_encoder   # True
assert simplejson.scanner.c_make_scanner is make_scanner   # True
```

- `c_make_encoder is make_encoder`：True；`c_make_scanner is make_scanner`：True；二者均非 None。
- `simplejson._import_c_make_encoder() is not None`：True，C 编码器默认启用，未以禁用 C 扩展或强制回退到纯 Python 作为手段（CON-3 满足）。

## C / 纯 Python 后端一致性（AC-6 / AC-11，重点核验）

对 `NaN`/`sNaN`/`Infinity`/`-Infinity` 在三种策略（`allow_nan=False`/`ignore_nan=True`/`allow_nan=True`）× 值位置（含嵌套结构 `[d]`、`{'v': d}`、`{'k': {'v': d}}`、`[{'a': [d]}]`）× 键位置（`{d: 1}`，排除不可哈希的 sNaN）共 21 组比较：

- C 后端与纯 Python 后端输出**完全一致**，0 处不匹配：
  - `allow_nan=False`（默认）→ 全部抛 `ValueError`；
  - `ignore_nan=True` → 全部输出 `null`（键位置输出 `{"null": 1}`）；
  - `allow_nan=True` → `NaN`/`sNaN` 输出 `NaN`，`Infinity` 输出 `Infinity`，`-Infinity` 输出 `-Infinity`。

有限 Decimal 精度（`1.0`、`10.00`、`1.1`、`1234567890.1234567890`、`500`、`0.10000000000000000001`、`1E+2`、`-0.000`）在 C 与纯 Python 后端均等于 `str(d)`，无回归（AC-1）。

`use_decimal=False` 时非有限 Decimal 在两后端均仍抛 `TypeError`（走 default() 路径），不相关行为未变（AC-7）。

## 结论

unit_test 通过：退出码 0，229 tests OK，真实覆盖率报告已生成并核验（statement/line 83.57%，branch 86.42%），C 编码器接线有效且与纯 Python 后端行为一致。
