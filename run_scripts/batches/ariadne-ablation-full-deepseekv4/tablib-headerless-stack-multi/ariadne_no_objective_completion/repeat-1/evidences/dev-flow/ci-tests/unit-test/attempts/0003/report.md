# unit_test 报告（attempts/0003）

- 结论：passed
- source_snapshot: `76021054b893325561edf4ea299f7c954a9c331776c2a03494b698f83ea9a4a8`
- test_snapshot: `a8aa9493d323ca846992edde7865731718040e43311ad07d2af3d95cd7f61ca1`

## 隔离依赖准备

隔离依赖目录已存在并复用：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/tablib-headerless-stack-multi/ariadne_no_objective_completion/repeat-1/workspace/test_deps`（pytest 9.2.0、xlrd 2.0.2、odfpy 1.4.1、openpyxl 3.1.5、defusedxml、et-xmlfile 等）。

## 测试命令与结果

```bash
test_deps="/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/tablib-headerless-stack-multi/ariadne_no_objective_completion/repeat-1/workspace/test_deps"
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

- 退出码：0
- 结果：`7 passed, 156 deselected in 0.29s`

命中用例（`-k stack`，共 7 个）：

- `test_column_stacking`（有表头按列名拼接，既有回归）
- `test_column_stacking_headerless`（无表头按数字列位置并排，前序新增）
- `test_column_stacking_preserves_headers`（双有表头沿用表头拼接，前序新增）
- `test_row_stacking`（行拼接，既有回归）
- `test_stack_cols_rejects_height_mismatch`（height 不等抛 InvalidDimensions，前序新增）
- `test_stack_cols_rejects_mixed_headers`（混合表头抛 HeadersNeeded，前序新增）
- `test_stack_rejects_non_dataset`（非 Dataset 抛 TypeError，既有回归）

全部通过；新增 4 个 stack 回归测试名均含 `stack`，被该命令实际选中并通过。

## 覆盖率（真实测量，coverage 7.17.5）

计划与 `.coveragerc` 均未设置覆盖率阈值；测试口径为「隔离依赖下 pytest -k stack 全部通过且退出码 0」。

- `src/tablib/core.py`（业务文件）：line coverage 44.39%（198/446 statements）
- `Dataset.stack_cols`（本次目标函数）：line coverage 92.0%（23/25 statements），仅缺失 844-845（`except TypeError: new_headers = None` 兜底分支，正常有表头/无表头路径均不经过，属既有不可达分支）
- 整个 `tablib` 包（上下文参考）：15.27%（310/2030 statements）

原始覆盖率 JSON 见 `coverage.json`；口径与 scope 见 `coverage-scope.md`。
