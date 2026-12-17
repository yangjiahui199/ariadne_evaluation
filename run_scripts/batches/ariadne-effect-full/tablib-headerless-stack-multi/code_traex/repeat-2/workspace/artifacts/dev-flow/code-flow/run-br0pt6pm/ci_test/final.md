完成。

本轮 ci_test 已执行并核验通过：

- **本地 review**：`git diff` 仅涉及 `src/tablib/core.py`（`Dataset.stack_cols` 及其 docstring）与 `tests/test_tablib.py`（新增 6 个含 `stack` 的回归测试），无禁止目录/文件改动，无 skip/xfail，无真实外部服务。
- **UT**：`PYTHONPATH="src:/tmp/tmp.3BFjorikMS" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → **9 passed, 156 deselected**，退出码 **0**。
- 四类回归均由函数名含 `stack` 的用例覆盖并被 `-k stack` 选中：双无表头、多列顺序、输入不可变、不兼容输入（HeadersNeeded/InvalidDimensions/TypeError）。
- 快照与实现产物一致（source/test/review 三组 ID 均匹配），本轮无代码变更。

已落盘业务证据（`ci.json`、`gate.json`、`results.jsonl`、`input.json`、`rule-review/attempts/0004/`、`unit-test/attempts/0004/`），并写入固定结果文件：

`artifacts/dev-flow/ci-tests/result.json` → `{"conclusion": "succeeded"}`