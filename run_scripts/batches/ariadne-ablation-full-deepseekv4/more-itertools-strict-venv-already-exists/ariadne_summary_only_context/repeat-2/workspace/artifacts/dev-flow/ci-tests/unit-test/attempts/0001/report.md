# unit_test 报告（attempt 0001）

- 结论：passed
- 解释器：`.venv-test/bin/python`（Python 3.11.2，由 `scripts/create_env.py --path .venv-test` 新建）
- 命令：`.venv-test/bin/python -m unittest discover -s tests -v`
- 退出码：0
- 结果：Ran 836 tests in 16.667s — OK (skipped=1)
- 完整输出：`unittest.log`（1135 行，已保留）

## split_into 相关覆盖

SplitIntoTests 新增 8 个 strict 相关测试全部通过：

- test_strict_exact_fit
- test_strict_extra_input_not_checked
- test_strict_false_matches_default
- test_strict_generator_no_readahead
- test_strict_is_keyword_only
- test_strict_none_yields_rest
- test_strict_raises_value_error_on_short_chunk
- test_strict_zero_size

既有 SplitIntoTests 用例全部保留并通过；`split_into` doctest 通过。未删除任何已有测试。

## 覆盖率

- 命令：`python3 -m coverage run --include="more_itertools/*.py" -m unittest discover -s tests && python3 -m coverage report --show-missing --fail-under=99`
- 口径：statement，scope `more_itertools/*.py`，阈值 99（项目 Makefile `coverage` target）
- 结果：TOTAL 1956 语句，6 miss，99.69%，`--fail-under=99` 退出码 0，通过。
- split_into 实现行被新测试完整覆盖；miss 行（more.py:3385、recipes.py 95-96/344-345/1064）均为本次变更外的既有未覆盖行。
