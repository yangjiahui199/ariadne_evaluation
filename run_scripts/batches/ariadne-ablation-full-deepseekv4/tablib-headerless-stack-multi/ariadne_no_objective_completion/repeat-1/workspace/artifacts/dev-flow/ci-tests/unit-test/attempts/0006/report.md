# unit_test 报告（attempts/0006）

- 结论：passed（完整 CI 五阶段成功后的最终本地 UT 复跑）
- source_snapshot: `76021054b893325561edf4ea299f7c954a9c331776c2a03494b698f83ea9a4a8`
- test_snapshot: `a8aa9493d323ca846992edde7865731718040e43311ad07d2af3d95cd7f61ca1`

## 隔离依赖准备

```bash
test_deps=$(mktemp -d)   # /tmp/tmp.GgfOKZ2lKj
python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
```

- 退出码：0

## 测试命令与结果

```bash
test_deps="/tmp/tmp.GgfOKZ2lKj"
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

- 退出码：0
- 结果：`7 passed, 156 deselected in 0.23s`

命中用例（`-k stack`，共 7 个）：`test_column_stacking`、`test_column_stacking_headerless`、`test_column_stacking_preserves_headers`、`test_row_stacking`、`test_stack_cols_rejects_height_mismatch`、`test_stack_cols_rejects_mixed_headers`、`test_stack_rejects_non_dataset`。全部通过。

## 覆盖率（真实测量，coverage 7.17.5）

- `src/tablib/core.py`（业务文件）：line coverage 44.39%（198/446 statements）
- `Dataset.stack_cols`（本次目标函数）：line coverage 91.67%（22/24 statements），仅缺失 844-845（`except TypeError` 兜底分支）
- 整个 `tablib` 包（上下文参考）：15.27%（310/2030 statements）

原始覆盖率 JSON 见 `coverage.json`；口径与 scope 见 `coverage-scope.md`。
