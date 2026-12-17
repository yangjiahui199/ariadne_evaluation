# implement 阶段更新日志（repeat-2，第四次更新）

## 结论
conclusion=succeeded，implementation_action=updated（按最新有效计划收敛为仅测试代码范围，补齐 T3 非有限 Decimal 双路径覆盖并更新实现记录，待 ci_test 本地 review + 单元测试）。

## 上游与既有产物核验
- prepare 已 succeeded，CLI `dev_sim` 0.2.9 且 snapshot_supported=true。
- requirement-plans 已 succeeded，当前有效 plan.json 为仅测试代码范围：R1-R6、AC1-AC11、T3/T5/T6/T8、C1-C9（changes.jsonl 第四次更新将实现类 TODO T1/T2/T4/T7 移出范围，TODO 收敛为仅测试代码）。
- 实现代码（encoder.py decimalstr、_speedups.c encoder_encode_decimal、CHANGES.txt 说明）已作为先前实现基线存在，本阶段不修改实现，仅核验其被回归测试覆盖。

## 发现的缺口（相对最新有效计划）
- T3 要求非有限 Decimal 三种策略回归测试「通过 _assert_both_encoders 覆盖 C 与纯 Python 双路径」，但既有 test_decimal_nan_allow/ignore/deny/key/nested 仅跑单一路径（未包 _assert_both_encoders）。
- AC5 要求 AC1-AC4、AC6-AC11 在纯 Python 与 C 后端均实际执行；有限精度 test_decimal_precision 也未双路径覆盖。

## 本次变更（仅测试代码）
- `simplejson/tests/test_decimal.py`：将 test_decimal_nan_allow、test_decimal_nan_ignore、test_decimal_nan_deny、test_decimal_nan_key、test_decimal_nan_nested、test_decimal_precision 的断言体抽取为 check() 并统一由 `_assert_both_encoders(check)` 驱动，使其在单次 `unittest discover` 下先跑默认 C 路径、再 `_toggle_speedups(False)` 临时切换纯 Python 路径并 finally 恢复，满足 R3/AC5 双路径要求。
- 既有 test_decimal_trailing_zero 与 test_float_no_drift 已使用 `_assert_both_encoders`，保持不动。
- 未修改 simplejson/encoder.py、simplejson/_speedups.c、CHANGES.txt、setup.py、pyproject.toml。

## 快照
- 更新 `artifacts/dev-flow/worktree/scope.json`：将生成产物 `.coverage` 与 `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（C5 构建产物、gitignored）显式排除出 source/review 扫描范围，避免构建产物污染源码/审查快照（构建产物不提交；.so 保留供测试 C 路径直接复用）。
- review 基线 baseline.json（ID 4d32cb19...，61 项）保持不变，未覆盖旧基线。
- 重算（`dev_sim snapshot --json`）：
  - source_snapshot=519f124f23121753e37d4e53f3ab2da9ab9bbf9442cdbc17002ea5424adc1d34（13 项，与既有一致，源码未变）
  - test_snapshot=7430fc98d355b4750de3c59f38222f2a99f49aabdec08cf2cdb009987b7784a4（35 项）
  - review_snapshot=1e3758dadb58dccddb1f175add1a7665d9b6666aef743a9b41992a168b00829b（61 项）
- review manifest 与 baseline.json 比对：61 项文件集合不变，仅 CHANGES.txt、simplejson/_speedups.c、simplejson/encoder.py、simplejson/tests/test_decimal.py 4 文件内容变化（前三者为先前实现基线，本阶段仅 test_decimal.py 有新增变更），无新增/删除业务文件。
- 原始快照响应与范围写入 implementations/source.json，与 implementation.json/result.json 对应同一版本。

## 门禁
todos_implemented=passed、diff_valid=passed、scope_valid=passed、snapshot_recorded=passed。

## 失效与后续
- 本阶段修改 simplejson/tests/test_decimal.py，使旧 ci_test 证据失效，result.json invalidated_nodes=["dev_flow_ablation/ci_test"]。
- 本地 review、`python3 -m unittest discover -s simplejson/tests` 单元测试及其命令/退出码/结果保存属于后续 ci_test 阶段（本阶段未运行）。

## 本地轻量自检（非 CI）
- `python3 -m py_compile simplejson/tests/test_decimal.py` 通过（仅语法校验，不构成 unittest 执行）。
