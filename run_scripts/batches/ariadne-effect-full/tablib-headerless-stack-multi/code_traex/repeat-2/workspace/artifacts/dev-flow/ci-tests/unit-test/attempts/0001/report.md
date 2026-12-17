# unit_test — 双无表头拼接成功

## 结论：passed（4 passed, 156 deselected，退出码 0）

## 命令

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

实际使用的 test_deps 目录：`/tmp/tmp.E8YbetZPzU`
实际执行命令：`PYTHONPATH="src:/tmp/tmp.E8YbetZPzU" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`

## 输出

```
....                                                                     [100%]
4 passed, 156 deselected in 0.33s
```

退出码：`0`

## 覆盖用例

- `test_row_stacking`
- `test_column_stacking`
- `test_column_stacking_without_headers`（新增）
- `test_stack_rejects_non_dataset`

## 说明

- `-o addopts=` 关闭 pytest.ini 的 `--cov` 等附加参数，仅跑 stack 相关用例。
- 隔离依赖安装到独立 target 目录，避免污染系统环境；原测试文件在收集时导入的格式插件 xlrd/odfpy/openpyxl 均可用。
- 原始输出见 `pytest.out`，退出码见 `exit_code.txt`。
