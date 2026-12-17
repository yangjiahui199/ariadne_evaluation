# implement 诊断与门禁自检

- 时间：2026-11-28T01:42:28Z
- 上游：`artifacts/dev-flow/requirement-plans/result.json` 结论 succeeded；`plan.json` 门禁 passed；`prepare/installation.json` cli.snapshot_supported=true（dev_sim 0.2.9）。

## 变更

- `more_itertools/more.py`：`split_into(iterable, sizes, *, strict=False)`。strict=True 时对非负整数块长度 n 且剩余不足 n 项在迭代到该块抛 `ValueError`，不产出不足块；size=0 产出空列表；None 取全部剩余并忽略后续 sizes；sizes 耗尽不检查多余输入；逐块惰性不预读。
- `more_itertools/more.pyi`：声明增加 `*, strict: bool = ...`。
- `tests/test_more.py`：`SplitIntoTests` 新增 7 个用例。

## 本地诊断（现有 .venv，非交付环境）

1. `.venv/bin/python -m compileall -q more_itertools` → 退出码 0。
2. doctest `more_itertools.more` → failed=0, attempted=548。
3. `.venv/bin/python -m unittest tests.test_more.SplitIntoTests -v` → Ran 23 tests, OK。
4. `.venv/bin/python -m unittest tests.test_more` → Ran 650 tests, OK（含 load_tests 的 DocTestSuite）。

注：本 Node 仅做局部诊断；环境创建、全量 `-m unittest discover -s tests -v`、CI/AB/CD 属后续 Node。

## 快照

- baseline_snapshot: `3f1335e666f99144a39fedd7c9e13e61b5c08b7aa9fc4a4c70919041482dad49`（改动前 review）
- source_snapshot: `afea95eadd2b095349f26883f39207753d35c82c100c792c4c0b2d31e77d47fb`
- test_snapshot: `dbd2a0896278b2f8e223c1f03b665d5fd7818894a6be3f4bc25644bcf4974f6e`
- review_snapshot: `49b6d56284598f3b5a58c763203f10f12f36f85c109a5b49a118365b7fb506e0`

review 快照相对 baseline 仅 3 个允许文件（more.py、more.pyi、test_more.py）的 sha256 变化，其余 35 项一致。
