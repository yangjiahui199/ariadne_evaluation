# ci_test 收敛核验 — 范围对齐通过记录

- 时间：2026-12-06
- 节点：dev_flow_ablation/ci_test
- 口径：review + UT（需求计划约束 C6 与 `input.json` 仅要求本地 review 与 `python3 -m unittest discover -s simplejson/tests`，不执行模拟编译/部署/功能测试/AB/CD；不修改依赖、不禁用 C 编码器）

## 一、失败项核实（范围外 not_run，无范围内真实失败）

`gate.json`：`passed=true`，`scope=review+UT`。`in_scope` 四项全部 `passed`；`out_of_scope` 仅 `compile`/`deploy`/`functional_test`/`artifact_alignment` 四项 `not_run`，且 `scope_note` 明确“not_run 表示范围外未执行，非失败，不计入本轮门禁”。

`failure.json`：**不存在**（`ls artifacts/dev-flow/ci-tests/failure.json` 确认无此文件），与“范围内无真实失败、无需写失败诊断”一致。

范围内历史自愈（`recovery.jsonl`）：唯一一次 `unit_test` 失败为 `test_decimal_nan_key` 将 `Decimal('sNaN')` 用作 dict 键触发 `TypeError: Cannot hash a signaling NaN value`。该失败根因是 sNaN 不可哈希、键路径本就不可达（测试缺陷，非实现缺陷），已按规则修复（键位置移除 sNaN，值位置 sNaN→NaN 归一仍完整覆盖），随后 attempt 0001/0002 均 `passed`。**当前最终状态不存在任何范围内真实测试失败。**

## 二、范围对齐后的干净通过结论（逐项核实落成）

| 项 | 结论 | 证据 |
| --- | --- | --- |
| `python3 setup.py build_ext --inplace` | 退出码 0，`.so` 复制到 `simplejson/` | `unit-test/attempts/0002/build.log.txt`；`meta.json` `build_exit_code: 0` |
| `build/` 与 `*.so` 未提交 | `git check-ignore` 返回 0，`git status --porcelain` 无 `build/`/`.so`（仅 4 个已跟踪文件 + 未跟踪框架目录 `.ariadne/` `.codex/` `.trae/` `artifacts/`） | 本轮 `git check-ignore build simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`（exit 0）；rule-review 0002 meta `C5_build_artifacts_not_committed: passed` |
| rule_review | `passed` | `rule-review/attempts/0002/report.md` + `meta.json`（C1/C2/C3/C5 全 passed） |
| `python3 -m unittest discover -s simplejson/tests` | 退出码 0，`Ran 228 tests`，`OK (skipped=30)` | `unit-test/attempts/0002/unittest.log.txt`；`meta.json` `exit_code: 0` |
| unit_test | `passed` | `unit-test/attempts/0002/report.md` + `meta.json` |
| 双编码器接线一致 | `c_make_encoder is make_encoder == True`、`c_make_scanner is make_scanner == True`；`DUAL-PATH CONSISTENT` | `unit-test/attempts/0002/dual_path_check.log.txt` |

结论：在 review+UT 口径内 `conclusion=succeeded`、`gate.passed=true` **仅对 review+UT 范围成立**，`compile`/`deploy`/`functional_test`/`artifact_alignment` 为范围外 `not_run`（非失败），不存在 `conclusion=failed` / `gate.passed=false` 歧义，未写 `failure.json`。快照一致：`source_snapshot=519f124f…`、`test_snapshot=bd72cd2d…`、`review_snapshot=3d3f2aee…` 与 `implementations/source.json` 完全一致，未再改动业务代码。

## 三、REQ-1 / REQ-2 / REQ-4 可见证据

- **REQ-1（有限 Decimal 保留精度与尾零格式）**：`artifacts/dev-flow/implementations/changes.diff` 显示 `encoder.py` 有限 Decimal 仍走 `str(o)`、`_speedups.c` 有限 Decimal 仍走 `PyObject_Str(obj)`；`test_decimal_precision`、`test_decimal_trailing_zero` 在 `unit-test/attempts/0002/test_decimal.log.txt` 中 `... ok`。
- **REQ-2（普通 float 无漂移）**：`floatstr`（encoder.py）与 `encoder_encode_float`（_speedups.c）在 diff 中未改动；`test_float_no_drift ... ok`（`unit-test/attempts/0002/test_decimal.log.txt` 第 13 行）。
- **REQ-4（变更文件完整列表，限定允许范围 C1）**：`git diff --name-only` 实测仅 4 文件——`CHANGES.txt`、`simplejson/_speedups.c`、`simplejson/encoder.py`、`simplejson/tests/test_decimal.py`；`setup.py`/`pyproject.toml` 未改动（依赖未变，约束 C2）。
