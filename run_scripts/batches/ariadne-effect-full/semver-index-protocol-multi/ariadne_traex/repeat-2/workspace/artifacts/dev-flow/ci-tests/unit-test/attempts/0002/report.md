# Unit Test：切片 start/stop 支持 `__index__`

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- Python：3.11.2
- 时间：2026-11-28T12:25:16Z

## 隔离依赖准备

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
```

- `test_deps` = `/tmp/tmp.D2JG98mQIY`
- 安装结果：`pytest 9.2.0`（含 `iniconfig`、`packaging`、`pluggy`、`pygments`）
- 退出码：`0`

（pip 打印了系统已装 `byted-gmpt-test-cli` 对 `packaging<26` 的版本范围依赖冲突警告；该冲突与本次隔离 `--target` 安装无关，且不影响测试执行，`packaging` 已在隔离目录内按 pytest 要求解析为 26.4。）

## 测试命令

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

- `-o addopts=` 清除配置中的 addopts，避免加载未安装的 pytest-cov/doctest 插件。

## 结果

```
........................................................................ [ 46%]
........................................................................ [ 92%]
...........                                                              [100%]
155 passed in 0.20s
```

- 退出码：`0`
- 覆盖 `tests/test_index.py`（含新增 `_IndexLike` 直接下标与切片 start/stop 用例）与 `tests/test_compare.py`，全部通过。

## 覆盖率

- 命令：`PYTHONPATH="src:$test_deps" python3 -m coverage run --source=semver --branch -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 口径：`source = semver`，`branch = True`（coverage.py 7.17.5，line-based）
- 实测（无阈值配置，按真实数值报告）：
  - statement coverage = 59.3%（292/492）
  - line coverage = 59.3%（292/492）
  - branch coverage = 42.4%（56/132）
- 详见 `coverage-report.txt`、`coverage.json`、`coverage-scope.txt`。
