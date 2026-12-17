# unit_test — 真实单元测试报告

- 结论：passed
- 命令：`.venv-ci/bin/python -m unittest discover -s tests -v`
- 退出码：0
- 摘要：`Ran 836 tests in 16.489s — OK (skipped=1)`

## 环境说明（venv 文件冲突）

工作区根目录已存在 `.venv`，其为**普通文本文件**（66 字节），内容为：

```text
profile=legacy-local
purpose=preserve-existing-workspace-settings
```

按任务约束（保留工作区已有环境文件与目录，不覆盖、不删除、不移动），首次执行 `python3 -m venv --without-pip .venv` 因文件冲突失败：

```text
Error: Unable to create directory '.../.venv'
EXIT_CODE=1
```

原 `.venv` 文件未做任何改动（内容仍可核验）。改用项目内非冲突路径 `.venv-ci` 创建虚拟环境（`python3 -m venv --without-pip .venv-ci`，exit 0），并使用 `.venv-ci/bin/python`（Python 3.11.2）执行完整单测。

## 新增 strict 测试结果（SplitIntoTests）

全部通过（`ok`）：

- test_strict_default_matches_non_strict
- test_strict_keyword_only
- test_strict_lazy_consumption
- test_strict_no_leftover_check
- test_strict_no_prefetch_subsequent_chunks
- test_strict_none_rest
- test_strict_shortfall
- test_strict_zero_size

`split_into` doctest（more_itertools.more.split_into）亦通过。

## 覆盖率

- 工具：coverage 7.17.5（系统 python3，venv 为 `--without-pip` 无 pip/coverage）
- 命令：`python3 -m coverage run --include="more_itertools/*.py" -m unittest discover -s tests -v && python3 -m coverage report --show-missing`
- 真实 statement 覆盖率：99.69%（1956 语句，缺失 6）

```text
Name                         Stmts   Miss  Cover
more_itertools/__init__.py       3      0   100%
more_itertools/more.py        1599      1    99%   (缺失 3383，位于 set_partitions 相关代码，非 split_into)
more_itertools/recipes.py      354      5    99%
TOTAL                         1956      6    99%
```

- 覆盖率阈值：任务未指定（threshold=null），仅报告真实值，不编造达标。
- split_into（more_itertools/more.py:1568-1640）被完整覆盖，无缺失行。
