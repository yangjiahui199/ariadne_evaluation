# Unit Test（第 1 次执行，R11 ② / A6 / T-CI-2）

- 时间：2026-11-28T15:19:50Z
- 隔离依赖：`/tmp/tmp.3RdPZUy6sJ`（`python3 -m pip install --target "$test_deps" "pytest>=8,<10"`，pytest 9.2.0，pip 退出码 0）

## 命令

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
```

## 结果

- 退出码：`0`
- 结果：`169 passed in 0.19s`

命令、退出码与结果已分别落盘于 `command.txt`、`exit_code.txt`、`pytest.log`。
