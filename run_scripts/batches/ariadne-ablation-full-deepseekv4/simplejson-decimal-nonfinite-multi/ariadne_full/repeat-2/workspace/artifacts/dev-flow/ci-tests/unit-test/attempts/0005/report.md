# unit_test 执行结果（attempt 0005）

结论：**通过**（exit_code=0，真实覆盖率已生成并核验）。本轮为文档更新轮，test_decimal.py 未再改动，重跑主测试命令与覆盖率以证明文档更新未破坏既有行为。

## 命令与结果

```bash
python3 setup.py build_ext --inplace
python3 -m unittest discover -s simplejson/tests
```

build_ext 退出码 0（见 `build_ext.log`），生成 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`；unittest 输出：

```
Ran 233 tests in 0.521s

OK (skipped=30)
```

- 退出码：0（全部通过）。
- 30 个 skip 均为套件中与运行环境/可选依赖相关的既有跳过（frozendict 不可用、heap types 需 Python 3.13+、refcount leak 需 debug build、subinterpreters 需 Python 3.12+），**无任何 Decimal 用例被跳过**。`simplejson.tests.test_decimal` 单独以 `-v` 运行确认 19 个用例全部 ok（含 `TestDecimalBackends.test_python_and_c_backends` 双后端覆盖），0 skip。
- 相对 attempt 0004 用例数不变（233 tests）；本轮仅改说明文档，未新增/删除测试（REQ-4/CON-1：说明不引入可验证行为变化则不改 test_decimal.py）。

## 真实覆盖率（coverage.py 7.17.5，含 branch）

覆盖范围：`simplejson` 包内 Python 源码，排除 `simplejson/tests/*`（见 `coverage_scope.json`）。C 扩展（`_speedups.c`）无法被 coverage.py 测量，其正确性通过接线检查与 C/纯 Python 两后端一致性核验覆盖。

- **主测试命令**（`unittest discover`）覆盖率：statement 53.73%（992 语句 533 覆盖/459 未覆盖）、branch 43.0%——单次 discover 以 C 后端为主，纯 Python 编码器大部分非 Decimal 路径未被触达，故该口径偏低，仅作参考。
- **双后端完整覆盖率**（对 C 后端 + `NoExtensionTestSuite` 纯 Python 后端各执行一遍，共 472 tests）：

```bash
python3 -m coverage run --source=simplejson --branch --omit='simplejson/tests/*' \
  -m simplejson.tests._cibw_runner .
# Ran 472 tests in 4.018s  OK (skipped=72)
```

| 口径 | 数值 | 分子/分母 |
| --- | --- | --- |
| statement | 83.57% | 829 / 992 |
| line | 83.57% | 829 / 992 |
| branch | 86.42% | 420 / 486 |

- 原始报告：`coverage_report.txt`、`coverage.json`、`.coverage`（数据文件）、`htmlcov/index.html`。
- 计划未设定覆盖率阈值；本报告按真实测量口径报告，不编造“达到某阈值”，也未缩小统计 scope（`ordered_dict.py`/`tool.py` 未被 UT 触达，如实计 0%，保留在分母中）。
- 本轮 encoder.py 仅 docstring 变化、执行路径未变，覆盖率数值与 attempt 0004 完全一致（statement/line 83.57%、branch 86.42%）。

## C 编码器启用与接线核验（AC-10 / REQ-8 / CON-3）

```python
import simplejson, simplejson.encoder, simplejson.scanner
from simplejson._speedups import make_encoder, make_scanner
assert simplejson.encoder.c_make_encoder is make_encoder   # True
assert simplejson.scanner.c_make_scanner is make_scanner   # True
```

- `c_make_encoder is make_encoder`：True；`c_make_scanner is make_scanner`：True；二者均非 None。
- C 编码器默认启用，未以禁用 C 扩展或强制回退纯 Python 作为手段（CON-3 满足）。
- git status 在构建后仅含 5 个源码修改文件与 4 个运行器目录，`build/` 目录与 `.so` 未进入 git 变更（CON-4 满足）。

## 文档更新未破坏既有行为

- 主测试命令 233 tests 全过、472 tests 双后端全过；`test_decimal.py` 19 用例（含双后端 `test_python_and_c_backends`、三种非有限策略、有限精度/尾零、float 无漂移）全部 ok，0 skip。
- 文档仅新增说明文本，未改动任何可执行逻辑，故既有 118 组 C/纯 Python 一致性结论与有限 Decimal 精度/尾零、非有限三策略结论保持有效。

## 结论

unit_test 通过：退出码 0，233 tests OK（skipped=30，无 Decimal 用例跳过），真实覆盖率报告已生成并核验（双后端完整 statement/line 83.57%、branch 86.42%；主命令 discover-only statement 53.73%），C 编码器接线有效（c_make_encoder/c_make_scanner 均非 None 且 is 成立）。
