# unit_test 报告（attempts/0001）

- 结论：passed
- source_snapshot: `0c7d8c95601a3d2e27fe3f7eb119d8d6503b0bb94a485c0b971f0f378d17eb2e`
- test_snapshot: `db8fe696b4afc9e689e462f3f77dab72aae256ddc0259d992cf7d4de643bee4f`

## 隔离依赖准备

```bash
test_deps=$(mktemp -d)   # /tmp/tmp.QP1c4tW7CT
python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
```

安装成功，退出码 0（pytest 9.2.0、xlrd 2.0.2、odfpy 1.4.1、openpyxl 3.1.5）。
仅有一个与系统包 `byted-gmpt-test-cli` 的 packaging 版本冲突提示，不影响隔离 target 目录。

## 测试命令与结果

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

- 退出码：0
- 结果：`6 passed, 156 deselected in 0.45s`

命中用例（`-k stack`）：

- `test_column_stacking`（有表头按列名拼接，既有回归）
- `test_column_stacking_headerless`（无表头按数字列位置并排，新增）
- `test_row_stacking`（行拼接，既有回归）
- `test_stack_cols_rejects_height_mismatch`（height 不等抛 InvalidDimensions，新增）
- `test_stack_cols_rejects_mixed_headers`（混合表头抛 HeadersNeeded，新增）
- `test_stack_rejects_non_dataset`（非 Dataset 抛 TypeError，既有回归）

## 覆盖率（真实测量，coverage 7.17.5）

计划与 `.coveragerc` 均未设置覆盖率阈值；测试口径（ACC-6）为「隔离依赖下 pytest -k stack 全部通过且退出码 0」。

- `src/tablib/core.py`（业务文件）：line coverage 44.39%（198/446 statements）
- `Dataset.stack_cols`（本次目标函数）：line coverage 91.67%（22/24 statements），仅缺失 808-809（`except TypeError: new_headers = None` 兜底分支，正常有表头/无表头路径均不经过，属既有不可达分支）
- 整个 `tablib` 包（上下文参考）：15.27%，因 `-k stack` 只执行 6 个用例、仅覆盖 stack 相关代码路径

原始覆盖率 JSON 见 `coverage.json`；口径与 scope 见 `coverage-scope.md`。
