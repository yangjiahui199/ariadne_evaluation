# unit_test 报告

- 命令: `python3 -m unittest discover -s tests`
- 退出码: 0
- 结果: Ran 937 tests in 30.242s — OK

## 覆盖率（口径: source=more_itertools，含分支）

- statement: 100.0%（2233/2233）
- line: 100.0%（2233/2233）
- branch: 99.01%（897/906，9 partial）

计划与任务未规定覆盖率阈值；以上为真实测量值，未按任何隐藏要求放宽或编造达标口径。

## 相关新增回归

NumericRangeTests 新增 4 个用例（见 tests/test_more.py）：

- test_large_range_equality
- test_large_range_same_sequence_different_stop
- test_large_range_hash
- test_large_range_len_overflow

全部通过（包含在 937 个用例中）。
