完成。

本轮 `ci_test`（仅 review + UT 范围）已执行并核验通过，固定结果文件已写入 `artifacts/dev-flow/ci-tests/result.json` 为 `{"conclusion": "succeeded"}`。

**本地 review**：实际变更仅涉及允许范围
- `src/tablib/core.py` 的 `Dataset.stack_cols` 及其 docstring；
- `tests/test_tablib.py` 的 stack 相关测试（6 个新增用例）；
- 未触碰依赖/构建/lint/CI 配置、stack_cols 以外代码或无关测试，`docs/` 无 `stack_cols` 说明需同步。
- 逻辑复核确认：校验顺序保持 `TypeError → HeadersNeeded → InvalidDimensions`；双有表头沿用 `self.headers + other.headers`；仅一侧有表头抛 `HeadersNeeded`（双向）；行数不匹配抛 `InvalidDimensions`（有/无表头两分支均生效）。

**UT**：隔离依赖安装于 `/tmp/tmp.3BFjorikMS`（pytest 9.2.0 / xlrd 2.0.2 / odfpy 1.4.1 / openpyxl 3.1.5），命令
`PYTHONPATH="src:/tmp/tmp.3BFjorikMS" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
退出码 `0`，结果 `9 passed, 156 deselected in 0.23s`。

业务证据已保存：`ci.json`、`gate.json`、`input.json`、`results.jsonl`（追加第 3 条摘要）及 `rule-review/attempts/0003`、`unit-test/attempts/0003`。compile/deploy/functional_test/AB/CD 按本轮范围要求未执行（记为 `not_run`）。