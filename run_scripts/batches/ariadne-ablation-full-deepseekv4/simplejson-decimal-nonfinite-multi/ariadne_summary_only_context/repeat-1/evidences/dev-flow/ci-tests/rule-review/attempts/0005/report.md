# rule_review 本地静态 review 报告（attempt 0005）

- 基线 commit：`846618cadca93299e92f67492590a20f0a06790a`
- 基线快照：`35dcd71ec59b44e11bd4b38a516ada5a527bfd267ca0b0c52114abbcb5ee1d03`（`artifacts/dev-flow/worktree/baseline.json`）
- 当前 review 快照：`38e41543bd059a4763bee55752ee4892ebe4d6acd0fc073e111b85e623426368`（`dev_sim snapshot . --manifest`，按 scope.json review 范围排除 build/artifacts/.ariadne/.dev_sim_data/.claude/.codex/.trae/__pycache__/.so）
- 比对方式：`dev_sim snapshot . --manifest` 与基线逐文件 sha256 比对。

## 一、改动清单（vs 基线逐文件比对）

| 文件 | 是否允许 | 性质 |
| --- | --- | --- |
| CHANGES.txt | 允许（说明文档） | 文档：Version 4.1.2 条目说明非有限 Decimal 策略与有限精度示例 |
| simplejson/encoder.py | 允许 | 文档（allow_nan/use_decimal/ignore_nan docstring）+ 功能（decimalstr + 4 处 Decimal 编码点改接） |
| simplejson/_speedups.c | 允许 | 功能：encoder_encode_decimal + 键/值 Decimal 分支改调 |
| simplejson/tests/test_decimal.py | 允许 | 测试：_both_encoders + 7 个新用例 |

`review_manifest_diff.log` 显示 changed 恰为上述 4 个文件，无新增/删除文件。

## 二、逐项核对

- 允许目录：4 个改动文件全部位于需求计划 `allowed_paths`（encoder.py、_speedups.c、test_decimal.py、CHANGES.txt）内。
- 禁止项：未修改依赖（pyproject.toml/setup.py 依赖、requirements 未动）；未禁用 C 编码器或强制回退纯 Python（`_speedups.c` 仍默认构建，wiring 检查 `c_make_encoder is make_encoder: True`）；未改变无关行为。
- 测试可发现性：新增用例位于 `simplejson/tests/test_decimal.py`，由 `python3 -m unittest discover -s simplejson/tests` 自动发现（227 项通过）。
- 未跳过旧用例、未放松既有断言、未依赖真实外部服务；`_both_encoders` 在单进程内覆盖 C 与纯 Python 两条编码路径。
- 文档准确性：CHANGES.txt 与 encoder.py docstring 描述的 allow_nan/ignore_nan 行为与实现一致（有限 Decimal 走 str() 保留精度/尾零；非有限遵循 float 的 allow_nan/ignore_nan 策略）。

## 三、结论

- 真实差异检查无违规，review 通过。无真实缺陷。
