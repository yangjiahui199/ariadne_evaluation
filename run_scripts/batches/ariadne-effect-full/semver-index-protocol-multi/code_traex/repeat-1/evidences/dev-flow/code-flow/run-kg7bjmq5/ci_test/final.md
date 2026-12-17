完成。

本轮 ci_test 已按 task 要求仅执行本地 review 与 UT：

- **rule_review（attempt 0004）**：review 快照对比基线，仅新增 `changelog.d/511.feature.rst`、修改 `docs/usage/access-parts-through-index.rst`、`src/semver/version.py`、`tests/test_index.py`，全部在允许范围内；`tests/test_index.py` 无 `skip`/`xfail`、未放松断言、未引入外部服务。
- **unit_test（attempt 0004）**：隔离 pytest 9.2.0，执行 `PYTHONPATH="src:/tmp/tmp.C1DHO0cQ6p" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`，退出码 0，**169 passed**。
- compile/deploy/functional_test 均为 `not_run`（任务不要求），未执行 AB/CD。

已落盘业务产物（ci.json、gate.json、input.json、attempts/0004 的 meta/report/pytest.out/review-manifest、results.jsonl、logs），并写入固定结果文件 `artifacts/dev-flow/ci-tests/result.json`：

```json
{"conclusion": "succeeded"}
```