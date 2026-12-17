# unit_test 结论（attempt 0007）

结论：**通过**。T9 CI 阶段在 T8 已审核候选（source_snapshot `7f10f37a…`）上依次运行计划要求的本地三项命令，均退出码 0；真实覆盖率（双后端完整口径）statement/line 83.57%、branch 86.42%，与 T8 一致；C 编码器接线有效。

## 1. 本地三项命令（按计划 REQ-6/CON-5/AC-9 固定顺序）

| # | 命令 | 退出码 | 结果 |
| --- | --- | --- | --- |
| 1 | `python3 -m unittest discover -s simplejson/tests` | 0 | Ran 233 tests in 0.516s OK (skipped=30) |
| 2 | `python3 setup.py build_ext --inplace` | 0 | running build_ext（.so 最新且可导入） |
| 3 | `python3 -m unittest simplejson.tests.test_decimal` | 0 | Ran 19 tests in 0.007s OK |

- 三项命令、退出码与原始输出见 `commands.json`、`discover_stdout.txt`、`build_ext_stdout.txt`、`test_decimal_stdout.txt`。
- `build_ext --inplace` 产出 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（构建目录 `build/` 与 `.so` 均被 `.gitignore` 忽略，未提交，CON-4/AC-9 满足）。
- 30 个 skip 均为环境性跳过（frozendict / Py3.13+ heap types / debug build refcount / subinterpreters 3.12+ 等），无 Decimal 用例被跳过；test_decimal 19 用例全部真实执行（0 skip）。

## 2. 覆盖率（双后端完整口径）

- 命令：`python3 -m coverage run --source=simplejson --branch --omit='simplejson/tests/*' -m simplejson.tests._cibw_runner .`（退出码 0，Ran 472 tests in 3.725s OK (skipped=72)）。
- `_cibw_runner` 运行完整套件两次：C speedups 路径 + NoExtensionTestSuite 纯 Python 路径，双后端合并为单一分母。
- statement/line 覆盖率 83.57%（829/992）、branch 覆盖率 86.42%（420/486），与 T8 验收口径一致，无漂移。
- 原始报告：`coverage_report.txt`、`coverage.json`、`htmlcov/index.html`、`coverage_scope.json`。

## 3. C 编码器接线（REQ-8/AC-10/CON-7）

```
from simplejson._speedups import make_encoder, make_scanner
simplejson.encoder.c_make_encoder is make_encoder  -> True
simplejson.scanner.c_make_scanner is make_scanner  -> True
c_make_encoder / c_make_scanner 均非 None
```

接线断言全部通过，证明未通过强制回退到纯 Python 绕过 C 分支（`_toggle_speedups(False)` 仅在测试用例内临时切换并 `finally` 恢复）。

## 4. 判定

本地三项命令全部成功（退出码 0）、真实覆盖率达标、C 编码器接线有效。unit_test 通过（status=passed）。
