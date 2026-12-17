# coverage scope（attempts/0005）

- 工具：coverage 7.17.5（系统已安装，仅用于测量，不参与 tablib 运行时/打包依赖）
- 测量命令：
  ```bash
  COVERAGE_FILE=/tmp/coverage_0005.data \
  PYTHONPATH="src:$test_deps" python3 -m coverage run --source=tablib -m pytest -o addopts= -q tests/test_tablib.py -k stack
  python3 -m coverage json -o coverage.json
  ```
- 覆盖率口径：line coverage（`--source=tablib`，源码目录 `src/tablib`）
- 测试选择：`-k stack`（7 个 stack 相关用例）
- 覆盖率阈值：计划 `plan.md` 与 `.coveragerc` 均未设定阈值；验收仅要求 `pytest -k stack` 全部通过且退出码 0，故本报告仅记录真实覆盖率，不声称「达到某阈值」。
- 关键数字：
  - `src/tablib/core.py`：198/446 statements，line coverage 44.39%
  - `Dataset.stack_cols`：22/24 statements，line coverage 91.67%（缺失 844-845，为 `except TypeError` 兜底分支）
  - 整个 `tablib` 包：310/2030 statements，15.27%（`-k stack` 窄选口径下的参考值）
