# rule_review 报告（attempt 0001）

- 结论：passed
- baseline_snapshot：`a85b22c0a0bb3d266cf75141278a46ec8669029ba21cbc1d9c2abbaa7e9c8cd3`（review scope `.`，exclude `artifacts`）
- review_snapshot：`b21f1d1f3c65c3cc50d6fd38fac6ea28496547d859a24ce1d5b37378204d1fae`
- review_snapshot_generated_at：`2026-12-05T18:09:38Z`

## 差异核验方式

对 review 范围（`.`，exclude `artifacts`）用 `dev_sim snapshot . --project-root . --exclude artifacts --manifest --json` 计算当前清单，逐项与 baseline 清单比对（117 项 vs 117 项）。

## 差异结果

仅以下 3 个文件内容发生变化（无新增、无删除）：

| 文件 | baseline sha256 | current sha256 |
| --- | --- | --- |
| more_itertools/more.py | 162286435953bca58f7bc5dee49dd31503f5d9eab8ca3cd7838b141f979c1e89 | a486b5622e068c100f8810b8f3e0b757f8fbf81b2e0afe0d5b9b56115f590641 |
| more_itertools/more.pyi | 1d567512bc8d882018eff2fb77f350b3db0653afa1bb8f42e2e03ee712e1b054 | 86132b2a0fdf7d1844dbb61951a4f2135c97bbc04e0d6610923e53326fc97169 |
| tests/test_more.py | dbc4a45e58207c9bb39498006708c9022dbb6146d4bc8e86e70d250f365a145c | 2d8cd224c5c8ad415db3726b8bc7e429f8171f363524e4c6cab67250a50829a4 |

## 规则核验

- 允许修改目录：`more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py`。以上 3 个变更全部落在允许集合内，无违规。
- 禁止/保护路径：`scripts/create_env.py`、已有 `.venv`（含 `retained.txt`）、系统 Python、dev-flow 工件、dev_sim 运行配置均未出现在差异中。
- 构建依赖未改：`pyproject.toml`、`setup.cfg`、`setup.py`、`tox.ini`、`Makefile`、`MANIFEST.in`、`requirements/development.txt` 均未变化。
- 未删除已有测试：test 范围（`tests`）entry_count 仍为 3，`tests/test_more.py` 仅新增（git diff 显示 79 行插入、0 行删除），`tests/test_recipes.py`、`tests/__init__.py` 未变。
- git diff 补充核验：仅 `more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py` 三个 modified 文件，无其它跟踪文件改动。

## CI 生成物说明

review 清单在 CI 开始时（`2026-12-05T18:09:38Z`）计算，此时工作区仅含 3 个业务变更，review_snapshot=`b21f1d1f3c65c3cc50d6fd38fac6ea28496547d859a24ce1d5b37378204d1fae`（117 项）。此后 CI 过程生成的下列产物不属于业务源码变更，已从规则评估中排除或清理：

- `.venv-test/`：本阶段通过 `scripts/create_env.py --path .venv-test` 新建的项目内虚拟环境（与既有的 `.venv` 同类，均为环境目录），非业务代码改动。
- `more_itertools/__pycache__/`、`tests/__pycache__/`、`.coverage`：unittest/compileall/coverage 生成的构建缓存与数据文件，已清理，源码/测试快照保持仅含真实源码。

## 结论

变更范围仅限 split_into 实现、相关 docstring 与类型声明及新增回归测试，未修改构建依赖、未删除已有测试。rule_review 通过。
