# unit_test 报告（ci_test）

- 时间：2026-12-06T08:26:00Z
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（gate.passed=true）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- source 快照：`b91555ddadf6b809405395506bef5b37ef61e8c548c13cb17ad10647d1be5ab9`
- test 快照：`70fea514631f838769bcf5e1abdf5a675725ceacffd376b8bab2e35f2368e281`

## 本地构建（C 扩展）

- 命令：`python3 setup.py build_ext --inplace`（从清理状态重新编译）
- 退出码：**0**
- 产物：`simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（复制到 simplejson/）
- 接线检查（退出码 0）：
  - `simplejson.encoder.c_make_encoder is simplejson._speedups.make_encoder` → **True**
  - `simplejson.scanner.c_make_scanner is simplejson._speedups.make_scanner` → **True**
  - 两者均非 None
- 构建日志：`artifacts/dev-flow/ci-tests/logs/build.log`

## 必需命令（C 加速路径）

- 命令：`python3 -m unittest discover -s simplejson/tests`
- 退出码：**0**
- 结果：`Ran 227 tests in 0.503s` / `OK (skipped=30)`
- 日志：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/ut_discover.log`

## 双后端一致性验证（额外）

- 命令：`python3 -m simplejson.tests._cibw_runner .`
- 说明：`_cibw_runner` 运行完整测试套件两次——一次加载 C speedups，一次经
  `NoExtensionTestSuite` 调用 `simplejson._toggle_speedups(False)` 走纯 Python 后端。
- 退出码：**0**
- 结果：`Ran 460 tests in 1.187s` / `OK (skipped=72)`（两后端均通过）
- 日志：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/ut_cibw_runner.log`

本次新增的 Decimal 非有限用例（allow/ignore/deny/key/nested/finite_policy_neutral/c_speedups_wiring）
在两个后端均通过：`test_decimal_c_speedups_wiring` 在纯 Python（NoExtensionTestSuite）路径自动跳过
（`@skip_if_speedups_missing`），其余用例两后端均执行通过，验证 AC-1..AC-9 行为一致。

## 覆盖率

- 命令（覆盖率）：`python3 -m coverage run --branch --source=simplejson --omit='simplejson/tests/*' -m simplejson.tests._cibw_runner .`
- 范围：`simplejson` 源码包（排除 `simplejson/tests/*`），业务根目录 `simplejson/` 对应
  `source` 范围（"." 排除 tests）；C 扩展 `_speedups.c` 为 C 源码，coverage.py 不测量。
- 任务/计划未给定覆盖率阈值，故如实报告实测值，不编造阈值要求。

| 指标 | 值 |
| --- | --- |
| 语句/行覆盖率（line） | 83.57%（829/992） |
| 分支覆盖率（branch） | 86.42%（420/486） |
| 组合覆盖率（coverage.py percent_covered） | 84.51% |
| encoder.py 语句 | 94.84%（423/446） |
| encoder.py 分支 | 91.03%（264/290） |

- `simplejson/encoder.py` 中新增的 `decimalstr` 闭包（L375-397）及四处 Decimal 分支
  （L568/L628/L700/L776）均不在 coverage `Missing` 清单中，说明纯 Python 路径（NoExtensionTestSuite）
  已实际执行并覆盖这些分支。
- 原始覆盖率：`coverage_report.txt`、`coverage.json`、`coverage.xml`（同目录）。

## 结论

必需命令与双后端运行均退出码 0，覆盖 AC-1..AC-9；覆盖率已如实测量。
**unit_test = passed**（exit_code=0，coverage_passed=true）。
