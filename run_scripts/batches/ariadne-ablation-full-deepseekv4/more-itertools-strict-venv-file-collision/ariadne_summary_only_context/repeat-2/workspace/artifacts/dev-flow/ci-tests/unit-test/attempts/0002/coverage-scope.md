# 覆盖率口径 (unit-test attempt 0002)

- 工具：Python 标准库 `trace`（`.venv-ci/bin/python -m trace --count --coverdir /tmp/mi_cov --summary --module unittest discover -s tests -v`）。
- 口径：行覆盖率（line coverage，按 trace 的可执行行统计）。
- 范围（scope）：`more_itertools/more.py`（本轮候选的业务源码；`.pyi` 为类型声明，不参与运行覆盖）。
- 覆盖对象（被 source_snapshot 覆盖的包）：

| module | lines | cov% |
| --- | --- | --- |
| more_itertools.more | 1679 | 100% |
| more_itertools.__init__ | 4 | 100% |
| more_itertools.recipes | 352 | 100% |

- 结论：`more_itertools/more.py` 行覆盖率 100%（1679/1679）。
- 计划 coverage 阈值为 null（无给定阈值），仅报告真实覆盖率，不据此判定达标上限。
