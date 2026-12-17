# 覆盖率口径（unit_test）

- 工具：coverage.py 7.18.0（安装在隔离依赖目录 `/tmp/tmp.AnaZm3DBzM`）。
- 测量范围（source scope）：`--source=src/tablib`（相对项目根，覆盖 `src/tablib` 全部业务源码）。
- 分支覆盖：启用 `--branch`。
- 测试选择：`python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（9 passed, 156 deselected）。
- 配置：项目根 `.coveragerc` 的 `[report] exclude_lines`（`pragma: no cover`、`if __name__ == "__main__":`）生效，共排除 32 行。
- 分母（totals）：num_statements=2027、covered_lines=318、num_branches=630、covered_branches=55。
- 结果：
  - statement coverage = 15.688209176122347%
  - line coverage = 14.038389160707565%
  - branch coverage = 8.73015873015873%
- 阈值：本轮任务未指定覆盖率阈值；按实际口径如实记录，不做“达标”推断。
