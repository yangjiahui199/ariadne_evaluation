# unit_test：第 1 次 `pytest -k stack`

- 生成时间：2026-11-28T13:48:30Z
- 隔离依赖目录：`/tmp/tmp.b6RJV7ZOBp`（`mktemp -d`）
- 依赖安装命令：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`，退出码 0
- 已安装：pytest 9.2.0、xlrd 2.0.2、odfpy 1.4.1、openpyxl 3.1.5

## 命令与结果

```bash
PYTHONPATH="src:/tmp/tmp.b6RJV7ZOBp" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

- 退出码：**0**
- 结果：**13 passed, 156 deselected in 0.23s**

`-o addopts=` 用于忽略 `pytest.ini` 的默认 `addopts`（含 `--cov=tablib --cov=tests` 等），确保按 task 指定口径只运行 `-k stack` 选中的 13 个 stack 用例。

## 覆盖率（真实测量，无阈值）

计划/task 未规定覆盖率阈值。使用系统 `coverage.py` 对 `tablib` 源码包按同一 `-k stack` 用例集真实测量：

- statement 覆盖率：**15.33%**（311/2029）
- line 覆盖率：**15.33%**（311/2029）
- branch：未测量（未启用 `--branch`）

原始报告见 `coverage-report.txt` / `coverage.xml` / `coverage.json`。
